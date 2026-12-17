use ed25519_dalek::{Signer, SigningKey};
use glafira_rust_plugin_host::{invoke, registry, verify_package, PluginManifest, RuntimeLimits, VerifiedPackage};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{collections::HashMap, fs, path::PathBuf, sync::atomic::{AtomicU64, Ordering}};

fn temp_dir() -> PathBuf {
    static NEXT: AtomicU64 = AtomicU64::new(0);
    let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!("glafira-plugin-test-{}-{sequence}", std::process::id()));
    let _ = fs::remove_dir_all(&path);
    fs::create_dir_all(&path).unwrap();
    path
}
fn hex(bytes: &[u8]) -> String { bytes.iter().map(|b| format!("{b:02x}")).collect() }

#[test]
fn verifies_signed_package_and_explicit_grant() {
    let dir = temp_dir();
    let wasm = b"not a valid module yet";
    fs::write(dir.join("plugin.wasm"), wasm).unwrap();
    let key = SigningKey::from_bytes(&[7u8; 32]);
    let mut manifest = json!({
        "manifest_version":1,"plugin_id":"sample-tool","publisher_id":"test-publisher","version":"1.0.0",
        "wasm_sha256":hex(&Sha256::digest(wasm)),"requested_capabilities":["sample.read"],"signature":""
    });
    let mut unsigned = manifest.clone();
    unsigned.as_object_mut().unwrap().remove("signature");
    let payload = serde_json::to_vec(&unsigned).unwrap();
    manifest["signature"] = json!(hex(&key.sign(&payload).to_bytes()));
    fs::write(dir.join("manifest.json"), serde_json::to_vec(&manifest).unwrap()).unwrap();
    let trust = HashMap::from([("test-publisher".to_string(), hex(&key.verifying_key().to_bytes()))]);
    let grants = HashMap::from([("sample-tool".to_string(), vec!["sample.read".to_string()])]);
    let verified = verify_package(&dir, &trust, &grants).unwrap();
    assert_eq!(verified.manifest.plugin_id, "sample-tool");
    assert!(verified.granted_capabilities.contains(&"sample.read".to_string()));
    let _ = fs::remove_dir_all(dir);
}

#[test]
fn rejects_ungranted_capability_and_tampered_wasm() {
    let dir = temp_dir();
    let wasm = b"module";
    fs::write(dir.join("plugin.wasm"), wasm).unwrap();
    let key = SigningKey::from_bytes(&[9u8; 32]);
    let mut manifest = json!({
        "manifest_version":1,"plugin_id":"sample-tool","publisher_id":"test-publisher","version":"1.0.0",
        "wasm_sha256":hex(&Sha256::digest(wasm)),"requested_capabilities":["device.read"],"signature":""
    });
    let mut unsigned = manifest.clone();
    unsigned.as_object_mut().unwrap().remove("signature");
    let payload = serde_json::to_vec(&unsigned).unwrap();
    manifest["signature"] = json!(hex(&key.sign(&payload).to_bytes()));
    fs::write(dir.join("manifest.json"), serde_json::to_vec(&manifest).unwrap()).unwrap();
    let trust = HashMap::from([("test-publisher".to_string(), hex(&key.verifying_key().to_bytes()))]);
    assert!(verify_package(&dir, &trust, &HashMap::new()).unwrap_err().contains("ungranted"));
    fs::write(dir.join("plugin.wasm"), b"tampered").unwrap();
    let grants = HashMap::from([("sample-tool".to_string(), vec!["device.read".to_string()])]);
    assert!(verify_package(&dir, &trust, &grants).unwrap_err().contains("SHA-256"));
    let _ = fs::remove_dir_all(dir);
}


#[test]
fn runtime_rejects_guest_imports_and_missing_abi() {
    let dir = temp_dir();
    let import_module = [
        0, 97, 115, 109, 1, 0, 0, 0,
        1, 4, 1, 96, 0, 0,
        2, 7, 1, 1, b'x', 1, b'y', 0, 0,
    ];
    let path = dir.join("plugin.wasm");
    fs::write(&path, import_module).unwrap();
    let package = VerifiedPackage {
        manifest: PluginManifest {
            manifest_version: 1, plugin_id: "sample-tool".into(), publisher_id: "test".into(),
            version: "1.0.0".into(), wasm_sha256: String::new(),
            requested_capabilities: vec![], signature: String::new(),
        },
        wasm_path: path.clone(), granted_capabilities: vec![],
    };
    assert!(invoke(&package, b"{}", RuntimeLimits::default()).unwrap_err().contains("imports are denied"));

    fs::write(&path, [0, 97, 115, 109, 1, 0, 0, 0]).unwrap();
    assert!(invoke(&package, b"{}", RuntimeLimits::default()).unwrap_err().contains("export memory"));
    let _ = fs::remove_dir_all(dir);
}

#[test]
fn runtime_enforces_input_fuel_and_memory_limits() {
    let dir = temp_dir();
    let path = dir.join("plugin.wasm");
    fs::write(&path, [0, 97, 115, 109, 1, 0, 0, 0]).unwrap();
    let package = VerifiedPackage {
        manifest: PluginManifest {
            manifest_version: 1, plugin_id: "sample-tool".into(), publisher_id: "test".into(),
            version: "1.0.0".into(), wasm_sha256: String::new(),
            requested_capabilities: vec![], signature: String::new(),
        },
        wasm_path: path.clone(), granted_capabilities: vec![],
    };
    let input_limited = RuntimeLimits { input_bytes: 1, ..RuntimeLimits::default() };
    assert!(invoke(&package, b"{}", input_limited).unwrap_err().contains("input exceeds limit"));

    // A one-page memory cannot be instantiated under a 1 KiB Store limit.
    fs::write(&path, [0, 97, 115, 109, 1, 0, 0, 0, 5, 3, 1, 0, 1]).unwrap();
    let memory_limited = RuntimeLimits { memory_bytes: 1024, ..RuntimeLimits::default() };
    assert!(invoke(&package, b"{}", memory_limited).unwrap_err().contains("instantiation failed"));

    // The start function loops forever; the finite fuel budget must stop instantiation.
    let looping_module = [
        0, 97, 115, 109, 1, 0, 0, 0,
        1, 4, 1, 96, 0, 0,
        3, 2, 1, 0,
        8, 1, 0,
        10, 9, 1, 7, 0, 3, 64, 12, 0, 11, 11,
    ];
    fs::write(&path, looping_module).unwrap();
    let fuel_limited = RuntimeLimits { fuel: 10, ..RuntimeLimits::default() };
    assert!(invoke(&package, b"{}", fuel_limited).unwrap_err().contains("instantiation failed"));
    let _ = fs::remove_dir_all(dir);
}

#[test]
fn plugin_enable_disable_is_explicit_and_list_ignores_transaction_dirs() {
    let root = temp_dir();
    let plugin = root.join("sample-tool");
    fs::create_dir_all(&plugin).unwrap();
    fs::write(plugin.join("manifest.json"), b"{}").unwrap();
    fs::create_dir_all(root.join(".sample-tool.installing")).unwrap();
    assert_eq!(registry::list(&root).unwrap(), vec!["sample-tool"]);
    assert!(!registry::is_enabled(&plugin));
    registry::set_enabled(&root, "sample-tool", true).unwrap();
    assert!(registry::is_enabled(&plugin));
    registry::set_enabled(&root, "sample-tool", false).unwrap();
    assert!(!registry::is_enabled(&plugin));
    let _ = fs::remove_dir_all(root);
}

#[cfg(unix)]
#[test]
fn failed_package_copy_preserves_existing_install_and_cleans_staging() {
    use std::os::unix::fs::symlink;
    let root = temp_dir();
    let source = root.join("source");
    let registry_root = root.join("registry");
    fs::create_dir_all(&source).unwrap();
    fs::create_dir_all(&registry_root).unwrap();
    let wasm = b"module";
    fs::write(source.join("plugin.wasm"), wasm).unwrap();
    let key = SigningKey::from_bytes(&[11u8; 32]);
    let mut manifest = json!({
        "manifest_version":1,"plugin_id":"sample-tool","publisher_id":"test-publisher","version":"1.0.0",
        "wasm_sha256":hex(&Sha256::digest(wasm)),"requested_capabilities":[],"signature":""
    });
    let mut unsigned = manifest.clone();
    unsigned.as_object_mut().unwrap().remove("signature");
    let payload = serde_json::to_vec(&unsigned).unwrap();
    manifest["signature"] = json!(hex(&key.sign(&payload).to_bytes()));
    fs::write(source.join("manifest.json"), serde_json::to_vec(&manifest).unwrap()).unwrap();
    fs::write(root.join("outside-secret"), b"do not follow").unwrap();
    symlink(root.join("outside-secret"), source.join("linked-file")).unwrap();

    let target = registry_root.join("sample-tool");
    fs::create_dir_all(&target).unwrap();
    fs::write(target.join("keep.txt"), b"old package remains").unwrap();
    let trust = HashMap::from([("test-publisher".to_string(), hex(&key.verifying_key().to_bytes()))]);
    let result = registry::install(&source, &registry_root, &trust, &HashMap::new());
    assert!(result.unwrap_err().contains("symlinks are not allowed"));
    assert_eq!(fs::read(target.join("keep.txt")).unwrap(), b"old package remains");
    assert!(!registry_root.join(".sample-tool.installing").exists());
    let _ = fs::remove_dir_all(root);
}
