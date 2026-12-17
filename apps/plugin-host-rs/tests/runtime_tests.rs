use ed25519_dalek::{Signer, SigningKey};
use glafira_rust_plugin_host::{
    canonical_manifest_payload, invoke, registry, verify_package, PluginManifest, RuntimeLimits,
};
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    fs,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

static NEXT_TEMP: AtomicU64 = AtomicU64::new(0);

fn temp_dir(label: &str) -> PathBuf {
    let sequence = NEXT_TEMP.fetch_add(1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!(
        "glafira-plugin-{label}-{}-{sequence}",
        std::process::id()
    ));
    let _ = fs::remove_dir_all(&path);
    fs::create_dir_all(&path).unwrap();
    path
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn valid_wasm() -> Vec<u8> {
    wat::parse_str(
        r#"(module
            (memory (export "memory") 1)
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64) (i64.const 0))
        )"#,
    )
    .unwrap()
}

fn create_signed_package(
    directory: &Path,
    wasm: &[u8],
    key: &SigningKey,
    capabilities: Vec<String>,
) -> (HashMap<String, String>, HashMap<String, Vec<String>>) {
    fs::create_dir_all(directory).unwrap();
    fs::write(directory.join("plugin.wasm"), wasm).unwrap();
    let mut manifest = PluginManifest {
        manifest_version: 1,
        plugin_id: "sample-tool".into(),
        publisher_id: "test-publisher".into(),
        version: "1.0.0".into(),
        wasm_sha256: hex(&Sha256::digest(wasm)),
        requested_capabilities: capabilities.clone(),
        signature: String::new(),
    };
    let payload = canonical_manifest_payload(&manifest).unwrap();
    manifest.signature = hex(&key.sign(&payload).to_bytes());
    fs::write(
        directory.join("manifest.json"),
        serde_json::to_vec(&manifest).unwrap(),
    )
    .unwrap();
    let trust = HashMap::from([(
        "test-publisher".to_string(),
        hex(&key.verifying_key().to_bytes()),
    )]);
    let grants = HashMap::from([("sample-tool".to_string(), capabilities)]);
    (trust, grants)
}

fn verified_wasm(
    wat_source: &str,
) -> (
    PathBuf,
    glafira_rust_plugin_host::VerifiedPackage,
    HashMap<String, String>,
    HashMap<String, Vec<String>>,
) {
    let directory = temp_dir("runtime");
    let wasm = wat::parse_str(wat_source).unwrap();
    let key = SigningKey::from_bytes(&[13u8; 32]);
    let (trust, grants) = create_signed_package(&directory, &wasm, &key, Vec::new());
    let package = verify_package(&directory, &trust, &grants).unwrap();
    (directory, package, trust, grants)
}

#[test]
fn verifies_signed_package_and_explicit_grant() {
    let directory = temp_dir("signed");
    let key = SigningKey::from_bytes(&[7u8; 32]);
    let (trust, grants) = create_signed_package(
        &directory,
        b"wasm-module-placeholder",
        &key,
        vec!["sample.read".into()],
    );
    let verified = verify_package(&directory, &trust, &grants).unwrap();
    assert_eq!(verified.manifest().plugin_id, "sample-tool");
    assert_eq!(verified.granted_capabilities(), &["sample.read"]);
    let _ = fs::remove_dir_all(directory);
}

#[test]
fn rejects_untrusted_publishers_and_invalid_signatures() {
    let directory = temp_dir("trust");
    let key = SigningKey::from_bytes(&[8u8; 32]);
    let (trust, grants) = create_signed_package(&directory, b"module", &key, Vec::new());
    assert!(verify_package(&directory, &HashMap::new(), &grants)
        .unwrap_err()
        .contains("publisher is not trusted"));
    let manifest_path = directory.join("manifest.json");
    let mut manifest: PluginManifest =
        serde_json::from_slice(&fs::read(&manifest_path).unwrap()).unwrap();
    manifest.signature = "00".repeat(64);
    fs::write(&manifest_path, serde_json::to_vec(&manifest).unwrap()).unwrap();
    assert!(verify_package(&directory, &trust, &grants)
        .unwrap_err()
        .contains("publisher signature verification failed"));
    let _ = fs::remove_dir_all(directory);
}

#[test]
fn rejects_ungranted_capabilities_and_tampered_wasm() {
    let directory = temp_dir("tamper");
    let key = SigningKey::from_bytes(&[9u8; 32]);
    let (trust, grants) = create_signed_package(
        &directory,
        b"original-module",
        &key,
        vec!["device.read".into()],
    );
    assert!(verify_package(&directory, &trust, &HashMap::new())
        .unwrap_err()
        .contains("ungranted capability"));
    fs::write(directory.join("plugin.wasm"), b"tampered").unwrap();
    assert!(verify_package(&directory, &trust, &grants)
        .unwrap_err()
        .contains("SHA-256"));
    let _ = fs::remove_dir_all(directory);
}

#[test]
fn invalid_update_preserves_existing_installed_package() {
    let source = temp_dir("source");
    let root = temp_dir("registry");
    let key = SigningKey::from_bytes(&[10u8; 32]);
    let (trust, grants) = create_signed_package(&source, &valid_wasm(), &key, Vec::new());
    fs::write(source.join(".enabled"), b"attacker-controlled").unwrap();
    let installed = root.join("sample-tool");
    fs::create_dir_all(&installed).unwrap();
    fs::write(installed.join("previous.txt"), b"previous-version").unwrap();
    fs::write(source.join("plugin.wasm"), b"modified-after-signing").unwrap();

    assert!(registry::install(&source, &root, &trust, &grants).is_err());
    assert_eq!(
        fs::read(installed.join("previous.txt")).unwrap(),
        b"previous-version"
    );
    assert!(!root.join(".sample-tool.installing").exists());
    assert!(!root.join(".sample-tool.previous").exists());
    let _ = fs::remove_dir_all(source);
    let _ = fs::remove_dir_all(root);
}

#[test]
fn valid_update_promotes_and_can_be_enabled_or_disabled() {
    let source = temp_dir("install-source");
    let root = temp_dir("install-root");
    let key = SigningKey::from_bytes(&[11u8; 32]);
    let (trust, grants) = create_signed_package(&source, &valid_wasm(), &key, Vec::new());
    let installed = registry::install(&source, &root, &trust, &grants).unwrap();
    assert_eq!(
        fs::read(installed.join("plugin.wasm")).unwrap(),
        valid_wasm()
    );
    assert!(!registry::is_enabled(&installed));
    registry::set_enabled(&root, "sample-tool", true).unwrap();
    assert!(registry::is_enabled(&installed));
    let _updated = registry::install(&source, &root, &trust, &grants).unwrap();
    assert!(
        registry::is_enabled(&installed),
        "operator enablement must survive package replacement"
    );
    registry::set_enabled(&root, "sample-tool", false).unwrap();
    assert!(!registry::is_enabled(&installed));
    let _ = fs::remove_dir_all(source);
    let _ = fs::remove_dir_all(root);
}

#[test]
fn publisher_supplied_enabled_marker_is_not_copied() {
    let source = temp_dir("publisher-marker-source");
    let root = temp_dir("publisher-marker-root");
    let key = SigningKey::from_bytes(&[14u8; 32]);
    let (trust, grants) = create_signed_package(&source, &valid_wasm(), &key, Vec::new());
    fs::write(source.join(".enabled"), b"publisher-forged-marker").unwrap();

    let installed = registry::install(&source, &root, &trust, &grants).unwrap();
    assert!(!registry::is_enabled(&installed));
    assert!(!installed.join(".enabled").exists());

    let _ = fs::remove_dir_all(source);
    let _ = fs::remove_dir_all(root);
}

#[test]
fn registry_lock_serializes_mutations_and_readers() {
    let root = temp_dir("registry-lock");
    let lock = registry::RegistryLock::acquire(&root).unwrap();
    assert!(registry::RegistryLock::acquire(&root).is_err());
    drop(lock);
    assert!(registry::RegistryLock::acquire(&root).is_ok());
    let _ = fs::remove_dir_all(root);
}

#[test]
fn install_rejects_invalid_wasm_abi_before_promotion() {
    let source = temp_dir("bad-abi-source");
    let root = temp_dir("bad-abi-root");
    let key = SigningKey::from_bytes(&[15u8; 32]);
    let invalid_wasm =
        wat::parse_str(r#"(module (memory (export "memory") 1) (func (export "wrong")))"#).unwrap();
    let (trust, grants) = create_signed_package(&source, &invalid_wasm, &key, Vec::new());

    assert!(registry::install(&source, &root, &trust, &grants).is_err());
    assert!(!root.join("sample-tool").exists());
    assert!(!root.join(".sample-tool.installing").exists());

    let _ = fs::remove_dir_all(source);
    let _ = fs::remove_dir_all(root);
}

#[test]
fn rejects_all_module_imports_before_instantiation() {
    let (directory, package, _, _) = verified_wasm(
        r#"(module
            (import "env" "ambient" (func))
            (memory (export "memory") 1)
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64) (i64.const 0))
        )"#,
    );
    assert!(invoke(&package, b"{}", RuntimeLimits::default())
        .unwrap_err()
        .contains("imports are denied"));
    let _ = fs::remove_dir_all(directory);
}

#[test]
fn enforces_abi_and_returns_bounded_json() {
    let (directory, package, _, _) = verified_wasm(
        r#"(module
            (memory (export "memory") 1)
            (data (i32.const 256) "{\22ok\22:true}")
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64)
                (i64.const 1099511627787))
        )"#,
    );
    let output = invoke(&package, b"{}", RuntimeLimits::default()).unwrap();
    assert_eq!(output, br#"{"ok":true}"#);
    let _ = fs::remove_dir_all(directory);
}

#[test]
fn enforces_fuel_and_memory_limits() {
    let (fuel_dir, fuel_package, _, _) = verified_wasm(
        r#"(module
            (memory (export "memory") 1)
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64)
                (loop $forever (br $forever))
                (i64.const 0))
        )"#,
    );
    let fuel_limits = RuntimeLimits {
        fuel: 1000,
        ..RuntimeLimits::default()
    };
    assert!(invoke(&fuel_package, b"{}", fuel_limits)
        .unwrap_err()
        .contains("exhausted fuel"));

    let (memory_dir, memory_package, _, _) = verified_wasm(
        r#"(module
            (memory (export "memory") 1024)
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64) (i64.const 0))
        )"#,
    );
    assert!(invoke(&memory_package, b"{}", RuntimeLimits::default())
        .unwrap_err()
        .contains("instantiation failed"));
    let _ = fs::remove_dir_all(fuel_dir);
    let _ = fs::remove_dir_all(memory_dir);
}

#[test]
fn rejects_oversized_input_before_running_guest_code() {
    let (directory, package, _, _) = verified_wasm(
        r#"(module
            (memory (export "memory") 1)
            (func (export "alloc") (param i32) (result i32) (i32.const 0))
            (func (export "plugin_run") (param i32 i32) (result i64) (i64.const 0))
        )"#,
    );
    let input = vec![b' '; 65_537];
    assert!(invoke(&package, &input, RuntimeLimits::default())
        .unwrap_err()
        .contains("input exceeds limit"));
    let _ = fs::remove_dir_all(directory);
}
