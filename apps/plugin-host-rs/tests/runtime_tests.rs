use ed25519_dalek::{Signer, SigningKey};
use glafira_rust_plugin_host::verify_package;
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
