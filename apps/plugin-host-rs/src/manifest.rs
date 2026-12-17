use ed25519_dalek::{Signature, Verifier, VerifyingKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::{HashMap, HashSet},
    fs,
    path::Path,
};

const MAX_MANIFEST_BYTES: u64 = 16 * 1024;
const MAX_WASM_BYTES: u64 = 64 * 1024 * 1024;
const MAX_REQUESTED_CAPABILITIES: usize = 32;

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

#[derive(Debug)]
pub struct VerifiedPackage {
    manifest: PluginManifest,
    wasm_bytes: Vec<u8>,
    granted_capabilities: Vec<String>,
}

impl VerifiedPackage {
    pub fn manifest(&self) -> &PluginManifest {
        &self.manifest
    }

    pub fn granted_capabilities(&self) -> &[String] {
        &self.granted_capabilities
    }

    pub(crate) fn wasm_bytes(&self) -> &[u8] {
        &self.wasm_bytes
    }
}

#[derive(Serialize)]
struct SignedPayload<'a> {
    manifest_version: u32,
    plugin_id: &'a str,
    publisher_id: &'a str,
    version: &'a str,
    wasm_sha256: &'a str,
    requested_capabilities: &'a [String],
}

/// Canonical version-1 signature payload, also used by publisher tooling.
pub fn canonical_manifest_payload(manifest: &PluginManifest) -> Result<Vec<u8>, String> {
    let payload = SignedPayload {
        manifest_version: manifest.manifest_version,
        plugin_id: &manifest.plugin_id,
        publisher_id: &manifest.publisher_id,
        version: &manifest.version,
        wasm_sha256: &manifest.wasm_sha256,
        requested_capabilities: &manifest.requested_capabilities,
    };
    serde_json::to_vec(&payload).map_err(|_| "manifest canonicalization failed".into())
}

fn decode_hex(input: &str) -> Result<Vec<u8>, String> {
    if input.len() % 2 != 0 || !input.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("invalid hex encoding".into());
    }
    (0..input.len())
        .step_by(2)
        .map(|i| {
            u8::from_str_radix(&input[i..i + 2], 16).map_err(|_| "invalid hex encoding".into())
        })
        .collect()
}

fn valid_plugin_id(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && !value.starts_with('-')
        && !value.ends_with('-')
        && value
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}

fn valid_capability(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 96
        && value.bytes().all(|b| {
            b.is_ascii_lowercase() || b.is_ascii_digit() || matches!(b, b'.' | b'-' | b'_')
        })
        && value.as_bytes()[0].is_ascii_lowercase()
        && value.as_bytes()[value.len() - 1].is_ascii_alphanumeric()
}

pub fn verify_package(
    directory: &Path,
    trusted_publishers: &HashMap<String, String>,
    grants: &HashMap<String, Vec<String>>,
) -> Result<VerifiedPackage, String> {
    let directory_metadata =
        fs::symlink_metadata(directory).map_err(|_| "package directory cannot be read")?;
    if !directory_metadata.file_type().is_dir() {
        return Err("package directory must not be a symlink or non-directory".into());
    }

    let manifest_path = directory.join("manifest.json");
    let manifest_metadata =
        fs::symlink_metadata(&manifest_path).map_err(|_| "manifest cannot be read")?;
    if !manifest_metadata.file_type().is_file() || manifest_metadata.len() > MAX_MANIFEST_BYTES {
        return Err("manifest must be a regular file within the size limit".into());
    }
    let manifest: PluginManifest =
        serde_json::from_slice(&fs::read(&manifest_path).map_err(|_| "manifest cannot be read")?)
            .map_err(|_| "manifest schema is invalid")?;

    if manifest.manifest_version != 1 {
        return Err("unsupported manifest version".into());
    }
    if !valid_plugin_id(&manifest.plugin_id) {
        return Err("invalid plugin identifier".into());
    }
    if manifest.version.is_empty()
        || manifest.version.len() > 64
        || manifest.publisher_id.is_empty()
        || manifest.publisher_id.len() > 96
    {
        return Err("invalid plugin metadata".into());
    }
    if manifest.requested_capabilities.len() > MAX_REQUESTED_CAPABILITIES
        || manifest
            .requested_capabilities
            .iter()
            .any(|capability| !valid_capability(capability))
        || manifest
            .requested_capabilities
            .iter()
            .collect::<HashSet<_>>()
            .len()
            != manifest.requested_capabilities.len()
    {
        return Err("invalid or duplicate capability request".into());
    }

    let public_key = decode_hex(
        trusted_publishers
            .get(&manifest.publisher_id)
            .ok_or("publisher is not trusted")?,
    )?;
    let key_bytes: [u8; 32] = public_key
        .try_into()
        .map_err(|_| "publisher key must be 32 bytes")?;
    let key = VerifyingKey::from_bytes(&key_bytes).map_err(|_| "publisher key is invalid")?;
    let signature_bytes = decode_hex(&manifest.signature)?;
    let signature_array: [u8; 64] = signature_bytes
        .try_into()
        .map_err(|_| "signature must be 64 bytes")?;
    let signature = Signature::from_bytes(&signature_array);
    key.verify(&canonical_manifest_payload(&manifest)?, &signature)
        .map_err(|_| "publisher signature verification failed")?;

    let wasm_path = directory.join("plugin.wasm");
    let wasm_metadata =
        fs::symlink_metadata(&wasm_path).map_err(|_| "plugin.wasm cannot be read")?;
    if !wasm_metadata.file_type().is_file() || wasm_metadata.len() > MAX_WASM_BYTES {
        return Err("plugin.wasm must be a regular file within the size limit".into());
    }
    let wasm_bytes = fs::read(&wasm_path).map_err(|_| "plugin.wasm cannot be read")?;
    let digest = format!("{:x}", Sha256::digest(&wasm_bytes));
    if digest != manifest.wasm_sha256 {
        return Err("plugin SHA-256 does not match manifest".into());
    }

    let granted = manifest.requested_capabilities.clone();
    if granted.iter().any(|capability| {
        !grants
            .get(&manifest.plugin_id)
            .is_some_and(|allowed| allowed.contains(capability))
    }) {
        return Err("plugin requests an ungranted capability".into());
    }

    Ok(VerifiedPackage {
        manifest,
        wasm_bytes,
        granted_capabilities: granted,
    })
}
