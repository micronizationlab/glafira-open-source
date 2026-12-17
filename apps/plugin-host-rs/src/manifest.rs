use ed25519_dalek::{Signature, Verifier, VerifyingKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{collections::HashMap, fs, path::{Path, PathBuf}};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PluginManifest {
    pub manifest_version: u32,
    pub plugin_id: String,
    pub publisher_id: String,
    pub version: String,
    pub wasm_sha256: String,
    pub requested_capabilities: Vec<String>,
    pub signature: String,
}

#[derive(Clone, Debug)]
pub struct VerifiedPackage {
    pub manifest: PluginManifest,
    pub wasm_path: PathBuf,
    pub granted_capabilities: Vec<String>,
}

fn decode_hex(input: &str) -> Result<Vec<u8>, String> {
    if input.len() % 2 != 0 || !input.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("invalid hex encoding".into());
    }
    (0..input.len()).step_by(2).map(|i| {
        u8::from_str_radix(&input[i..i + 2], 16).map_err(|_| "invalid hex encoding".into())
    }).collect()
}

fn canonical_payload(manifest: &PluginManifest) -> Result<Vec<u8>, String> {
    let mut value = serde_json::to_value(manifest).map_err(|_| "manifest serialization failed")?;
    value.as_object_mut().ok_or("manifest must be an object")?.remove("signature");
    serde_json::to_vec(&value).map_err(|_| "manifest canonicalization failed".into())
}

pub fn verify_package(
    directory: &Path,
    trusted_publishers: &HashMap<String, String>,
    grants: &HashMap<String, Vec<String>>,
) -> Result<VerifiedPackage, String> {
    let manifest_path = directory.join("manifest.json");
    let manifest: PluginManifest = serde_json::from_slice(
        &fs::read(&manifest_path).map_err(|_| "manifest cannot be read")?
    ).map_err(|_| "manifest schema is invalid")?;
    if manifest.manifest_version != 1 {
        return Err("unsupported manifest version".into());
    }
    if manifest.plugin_id.is_empty()
        || manifest.plugin_id.len() > 64
        || !manifest.plugin_id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
        || manifest.plugin_id.starts_with('-')
        || manifest.plugin_id.ends_with('-')
    {
        return Err("invalid plugin identifier".into());
    }
    if manifest.version.is_empty() || manifest.version.len() > 64
        || manifest.publisher_id.is_empty() || manifest.publisher_id.len() > 96 {
        return Err("invalid plugin metadata".into());
    }
    if manifest.requested_capabilities.iter().any(|c| c.is_empty() || c.len() > 96)
        || manifest.requested_capabilities.iter().collect::<std::collections::HashSet<_>>().len() != manifest.requested_capabilities.len() {
        return Err("invalid or duplicate capability request".into());
    }
    let public_key = decode_hex(trusted_publishers.get(&manifest.publisher_id).ok_or("publisher is not trusted")?)?;
    let key_bytes: [u8; 32] = public_key.try_into().map_err(|_| "publisher key must be 32 bytes")?;
    let key = VerifyingKey::from_bytes(&key_bytes).map_err(|_| "publisher key is invalid")?;
    let signature_bytes = decode_hex(&manifest.signature)?;
    let signature_array: [u8; 64] = signature_bytes.try_into().map_err(|_| "signature must be 64 bytes")?;
    let signature = Signature::from_bytes(&signature_array);
    key.verify(&canonical_payload(&manifest)?, &signature).map_err(|_| "publisher signature verification failed")?;

    let wasm_path = directory.join("plugin.wasm");
    let wasm = fs::read(&wasm_path).map_err(|_| "plugin.wasm cannot be read")?;
    let digest = format!("{:x}", Sha256::digest(&wasm));
    if digest != manifest.wasm_sha256 {
        return Err("plugin SHA-256 does not match manifest".into());
    }
    let granted = grants.get(&manifest.plugin_id).cloned().unwrap_or_default();
    if manifest.requested_capabilities.iter().any(|cap| !granted.contains(cap)) {
        return Err("plugin requests an ungranted capability".into());
    }
    Ok(VerifiedPackage { manifest, wasm_path, granted_capabilities: granted })
}
