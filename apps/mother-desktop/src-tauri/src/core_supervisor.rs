#[cfg(test)]
#[path = "update_transaction.rs"]
mod update_transaction;

use hmac::{Hmac, Mac};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsString,
    fs::{self, File, OpenOptions},
    io::{self, BufRead, BufReader, Read, Write},
    net::{SocketAddr, TcpStream},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{compiler_fence, AtomicBool, Ordering},
        mpsc::{self, RecvTimeoutError},
        Arc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

const STARTUP_TIMEOUT: Duration = Duration::from_secs(60);
const LOOPBACK_HOST: &str = "127.0.0.1";
const MAX_LOG_BYTES: u64 = 1024 * 1024;
const SHUTDOWN_PATH: &str = "/internal/bridge/shutdown";
const GRACEFUL_SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(85);
const READER_JOIN_TIMEOUT: Duration = Duration::from_secs(2);

#[cfg(windows)]
struct WindowsProcessJob {
    handle: usize,
}

#[cfg(windows)]
impl WindowsProcessJob {
    fn assign(child: &Child) -> Result<Self, String> {
        use std::os::windows::io::AsRawHandle;
        use windows_sys::Win32::{
            Foundation::{CloseHandle, GetLastError, HANDLE},
            System::JobObjects::{
                AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
                SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
                JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
            },
        };

        unsafe {
            let job = CreateJobObjectW(std::ptr::null(), std::ptr::null());
            if job.is_null() {
                return Err(format!(
                    "cannot create Core Lite Windows job object: {}",
                    GetLastError()
                ));
            }

            let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
            limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            let configured = SetInformationJobObject(
                job,
                JobObjectExtendedLimitInformation,
                &limits as *const _ as *const std::ffi::c_void,
                std::mem::size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
            );
            if configured == 0 {
                let error = GetLastError();
                CloseHandle(job);
                return Err(format!("cannot configure Core Lite job object: {error}"));
            }

            let process = child.as_raw_handle() as HANDLE;
            if AssignProcessToJobObject(job, process) == 0 {
                let error = GetLastError();
                CloseHandle(job);
                return Err(format!(
                    "cannot assign Core Lite to its job object: {error}"
                ));
            }

            // The child does not create subprocesses during startup. Assign it
            // to the kill-on-close job immediately after spawn; do not attempt to
            // treat the process handle as a primary-thread handle.
            Ok(Self {
                handle: job as usize,
            })
        }
    }

    fn terminate(&self) -> Result<(), String> {
        use windows_sys::Win32::{
            Foundation::{GetLastError, HANDLE},
            System::JobObjects::TerminateJobObject,
        };
        let result = unsafe { TerminateJobObject(self.handle as HANDLE, 1) };
        if result == 0 {
            Err(format!(
                "cannot terminate Core Lite Windows job object: {}",
                unsafe { GetLastError() }
            ))
        } else {
            Ok(())
        }
    }
}

#[cfg(windows)]
impl Drop for WindowsProcessJob {
    fn drop(&mut self) {
        unsafe {
            windows_sys::Win32::Foundation::CloseHandle(
                self.handle as windows_sys::Win32::Foundation::HANDLE,
            );
        }
    }
}

pub struct Secret(Vec<u8>);

impl Secret {
    pub fn new(bytes: Vec<u8>) -> Self {
        Self(bytes)
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.0
    }

    pub fn as_mut_bytes(&mut self) -> &mut [u8] {
        &mut self.0
    }

    /// Append bytes while keeping secret-bearing allocations owned by this
    /// zeroizing buffer. Callers must reserve capacity before appending secrets.
    pub fn reserve(&mut self, additional: usize) {
        self.0.reserve(additional);
    }

    pub fn push(&mut self, byte: u8) {
        self.0.push(byte);
    }

    pub fn extend_from_slice(&mut self, bytes: &[u8]) {
        self.0.extend_from_slice(bytes);
    }

    pub fn as_str(&self) -> Result<&str, String> {
        std::str::from_utf8(&self.0).map_err(|_| "secret is not valid UTF-8".to_string())
    }

    pub fn clear(&mut self) {
        for byte in &mut self.0 {
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        compiler_fence(Ordering::SeqCst);
    }
}

impl Drop for Secret {
    fn drop(&mut self) {
        self.clear();
    }
}

const BRIDGE_ENVIRONMENT_KEYS: [&str; 4] = [
    "GLAFIRA_BRIDGE_HOST",
    "GLAFIRA_BRIDGE_PORT",
    "GLAFIRA_BRIDGE_TLS_CERT_FILE",
    "GLAFIRA_BRIDGE_TLS_KEY_FILE",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct BridgeEnvironment {
    host: String,
    port: String,
    tls_cert_file: String,
    tls_key_file: String,
}

impl BridgeEnvironment {
    pub(crate) fn from_values(
        host: &str,
        port: u16,
        certificate: &Path,
        private_key: &Path,
    ) -> Result<Self, String> {
        let address = host
            .parse::<std::net::Ipv4Addr>()
            .map_err(|_| "Bridge host must be a specific IPv4 address".to_string())?;
        if address.is_loopback() || address.is_unspecified() || address.is_multicast() {
            return Err("Bridge host must be a specific non-loopback IPv4 address".to_string());
        }
        if port == 0 || !certificate.is_absolute() || !private_key.is_absolute() {
            return Err("Bridge TLS port and certificate paths are invalid".to_string());
        }
        if certificate == private_key {
            return Err("Bridge TLS certificate and private key paths must differ".to_string());
        }
        let tls_cert_file = certificate
            .to_str()
            .ok_or_else(|| "Bridge TLS certificate path is not valid Unicode".to_string())?
            .to_string();
        let tls_key_file = private_key
            .to_str()
            .ok_or_else(|| "Bridge TLS private-key path is not valid Unicode".to_string())?
            .to_string();
        Ok(Self {
            host: address.to_string(),
            port: port.to_string(),
            tls_cert_file,
            tls_key_file,
        })
    }

    fn from_lookup(
        mut lookup: impl FnMut(&str) -> Option<OsString>,
    ) -> Result<Option<Self>, String> {
        let values = BRIDGE_ENVIRONMENT_KEYS.map(|name| lookup(name));
        if values.iter().any(Option::is_none) {
            return Ok(None);
        }
        let mut values = values.into_iter();
        let host = values.next().and_then(|value| value?.into_string().ok());
        let port = values.next().and_then(|value| value?.into_string().ok());
        let tls_cert_file = values.next().and_then(|value| value?.into_string().ok());
        let tls_key_file = values.next().and_then(|value| value?.into_string().ok());
        let (Some(host), Some(port), Some(tls_cert_file), Some(tls_key_file)) =
            (host, port, tls_cert_file, tls_key_file)
        else {
            return Ok(None);
        };
        let Ok(port) = port.parse::<u16>() else {
            return Ok(None);
        };
        match Self::from_values(
            &host,
            port,
            Path::new(&tls_cert_file),
            Path::new(&tls_key_file),
        ) {
            Ok(environment) => Ok(Some(environment)),
            Err(_) => Ok(None),
        }
    }

    fn from_manifest(data_dir: &Path) -> Result<Option<Option<Self>>, String> {
        use std::fs;
        use std::io::Read;

        let root = data_dir.join("bridge-tls");
        let root_metadata = match fs::symlink_metadata(&root) {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(_) => return Err("Bridge TLS storage directory is unavailable".to_string()),
        };
        if root_metadata.file_type().is_symlink() || !root_metadata.is_dir() {
            return Err("Bridge TLS storage directory is not a trusted directory".to_string());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if root_metadata.file_attributes() & 0x400 != 0 {
                return Err("Bridge TLS storage directory is a reparse point".to_string());
            }
        }

        let manifest = root.join("active.json");
        let manifest_metadata = match fs::symlink_metadata(&manifest) {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(_) => return Err("Bridge TLS active manifest is unavailable".to_string()),
        };
        if manifest_metadata.file_type().is_symlink() || !manifest_metadata.is_file() {
            return Err("Bridge TLS active manifest is not a regular file".to_string());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if manifest_metadata.file_attributes() & 0x400 != 0 {
                return Err("Bridge TLS active manifest is a reparse point".to_string());
            }
        }
        if manifest_metadata.len() > 1024 {
            return Err("Bridge TLS active manifest exceeds its size limit".to_string());
        }
        let mut manifest_bytes = Vec::with_capacity(manifest_metadata.len() as usize);
        let manifest_file = fs::File::open(&manifest)
            .map_err(|_| "Bridge TLS active manifest cannot be read".to_string())?;
        manifest_file
            .take(1025)
            .read_to_end(&mut manifest_bytes)
            .map_err(|_| "Bridge TLS active manifest cannot be read".to_string())?;
        if manifest_bytes.len() > 1024 {
            return Err("Bridge TLS active manifest exceeds its size limit".to_string());
        }
        let value: serde_json::Value = serde_json::from_slice(&manifest_bytes)
            .map_err(|_| "Bridge TLS active manifest is invalid".to_string())?;
        let object = value
            .as_object()
            .ok_or_else(|| "Bridge TLS active manifest schema is invalid".to_string())?;
        if object.len() != 3
            || !object.contains_key("generation")
            || !object.contains_key("bind_host")
            || !object.contains_key("bind_port")
        {
            return Err("Bridge TLS active manifest schema is invalid".to_string());
        }
        if value
            .get("generation")
            .is_some_and(serde_json::Value::is_null)
        {
            if !value
                .get("bind_host")
                .is_some_and(serde_json::Value::is_null)
                || !value
                    .get("bind_port")
                    .is_some_and(serde_json::Value::is_null)
            {
                return Err("Disabled Bridge TLS manifest is invalid".to_string());
            }
            return Ok(Some(None));
        }
        let generation = value
            .get("generation")
            .and_then(serde_json::Value::as_str)
            .filter(|value| {
                value.len() == 32
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
            })
            .ok_or_else(|| "Bridge TLS generation reference is invalid".to_string())?;
        let host = value
            .get("bind_host")
            .and_then(serde_json::Value::as_str)
            .ok_or_else(|| "Bridge TLS active host is invalid".to_string())?;
        let port = value
            .get("bind_port")
            .and_then(serde_json::Value::as_u64)
            .and_then(|value| u16::try_from(value).ok())
            .filter(|value| *value != 0)
            .ok_or_else(|| "Bridge TLS active port is invalid".to_string())?;
        let generation_dir = root.join(generation);
        let certificate = generation_dir.join("certificate.pem");
        let private_key = generation_dir.join("private-key.pem");
        Self::from_values(host, port, &certificate, &private_key)
            .map(Some)
            .map(Some)
    }

    pub(crate) fn host(&self) -> &str {
        &self.host
    }

    pub(crate) fn port(&self) -> &str {
        &self.port
    }

    pub(crate) fn generation(&self) -> Option<String> {
        let generation = Path::new(&self.tls_cert_file)
            .parent()?
            .file_name()?
            .to_str()?;
        if generation.len() == 32
            && generation
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            Some(generation.to_string())
        } else {
            None
        }
    }

    fn apply_to(&self, command: &mut Command) {
        command
            .env("GLAFIRA_BRIDGE_HOST", &self.host)
            .env("GLAFIRA_BRIDGE_PORT", &self.port)
            .env("GLAFIRA_BRIDGE_TLS_CERT_FILE", &self.tls_cert_file)
            .env("GLAFIRA_BRIDGE_TLS_KEY_FILE", &self.tls_key_file);
    }
}

fn validate_update_candidate_path(path: &Path, directory: bool) -> Result<PathBuf, String> {
    for component in path.ancestors().collect::<Vec<_>>().into_iter().rev() {
        let metadata = fs::symlink_metadata(component)
            .map_err(|_| "Core Lite candidate path is unavailable".to_string())?;
        if metadata.file_type().is_symlink() {
            return Err("Core Lite candidate path contains a symbolic link".to_string());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err("Core Lite candidate path contains a reparse point".to_string());
            }
        }
    }
    let absolute = path
        .canonicalize()
        .map_err(|_| "Core Lite candidate path is unavailable".to_string())?;
    let metadata = fs::symlink_metadata(&absolute)
        .map_err(|_| "Core Lite candidate path is unavailable".to_string())?;
    if (directory && !metadata.is_dir()) || (!directory && !metadata.is_file()) {
        return Err("Core Lite candidate path has the wrong file type".to_string());
    }
    Ok(absolute)
}

fn hash_update_candidate(path: &Path) -> Result<String, String> {
    let mut file = File::open(path)
        .map_err(|_| "Core Lite candidate executable cannot be opened".to_string())?;
    let mut digest = Sha256::new();
    let mut buffer = [0u8; 64 * 1024];
    loop {
        let count = file
            .read(&mut buffer)
            .map_err(|_| "Core Lite candidate executable cannot be read".to_string())?;
        if count == 0 {
            break;
        }
        digest.update(&buffer[..count]);
    }
    Ok(format!("{:x}", digest.finalize()))
}

pub struct CoreHttpResponse {
    pub status: u16,
    pub body: Vec<u8>,
}

pub struct CoreSupervisor {
    child: Child,
    address: SocketAddr,
    executable: PathBuf,
    data_dir: PathBuf,
    cancellation: Arc<AtomicBool>,
    bridge_environment: Option<BridgeEnvironment>,
    model_environment: Option<ModelEnvironment>,
    setup_token: Option<Secret>,
    bridge_secret: Secret,
    #[cfg(test)]
    endpoint: String,
    stdout_reader: Option<JoinHandle<()>>,
    stderr_reader: Option<JoinHandle<()>>,
    log_path: PathBuf,
    shutdown_complete: bool,
    #[cfg(windows)]
    _process_job: WindowsProcessJob,
}

pub struct CoreRequestContext {
    address: SocketAddr,
    bridge_secret: Secret,
}

impl CoreRequestContext {
    /// A generation request is deliberately the only model operation exposed by
    /// this detached context. The same-connection HMAC challenge proves that
    /// the listener is the exact Core process whose secret was snapshotted.
    pub fn request_model_generation(
        &self,
        session_token: &[u8],
        body: &[u8],
        cancelled: &AtomicBool,
    ) -> Result<CoreHttpResponse, String> {
        request_core_inner(
            self.address,
            None,
            self.bridge_secret.as_bytes(),
            "POST",
            "/owner/v1/model/generate",
            None,
            Some(session_token),
            Some(body),
            None,
            RequestLimits::model_generation(),
            Some(cancelled),
        )
    }

    /// The task queue is exposed only through fixed owner routes. No body,
    /// arbitrary path, method override or renderer-selected URL is accepted.
    pub fn request_owner_task_queue(
        &self,
        session_token: &[u8],
        method: &str,
        path: &str,
    ) -> Result<CoreHttpResponse, String> {
        if !task_queue_request_allowed(method, path) {
            return Err("Task queue request is not allowlisted".to_string());
        }
        let request_sent = AtomicBool::new(false);
        match request_core_inner_with_progress(
            self.address,
            None,
            self.bridge_secret.as_bytes(),
            method,
            path,
            None,
            Some(session_token),
            None,
            None,
            RequestLimits::task_queue(),
            None,
            Some(&request_sent),
        ) {
            Err(error) => Err(task_queue_transport_error(
                method,
                request_sent.load(Ordering::Acquire),
                &error,
            )),
            response => response,
        }
    }
}

fn task_queue_transport_error(method: &str, request_sent: bool, _error: &str) -> String {
    if method == "POST" && request_sent {
        "task_outcome_unknown: refresh task state before retrying".to_string()
    } else {
        "core_unavailable: local task queue request failed".to_string()
    }
}

fn valid_task_queue_id(value: &str) -> bool {
    let bytes = value.as_bytes();
    !bytes.is_empty()
        && bytes.len() <= 128
        && bytes[0].is_ascii_alphanumeric()
        && bytes
            .iter()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(*byte, b'.' | b'_' | b':' | b'-'))
}

fn task_queue_request_allowed(method: &str, path: &str) -> bool {
    if method == "GET" {
        if let Some(query) = path.strip_prefix("/owner/v1/task-queue?limit=") {
            if let Some((limit, offset)) = query.split_once("&offset=") {
                if offset.contains('&')
                    || !limit.bytes().all(|byte| byte.is_ascii_digit())
                    || !offset.bytes().all(|byte| byte.is_ascii_digit())
                {
                    return false;
                }
                return limit
                    .parse::<u32>()
                    .is_ok_and(|value| (1..=100).contains(&value))
                    && offset.parse::<u32>().is_ok_and(|value| value <= 1000);
            }
            return false;
        }
        if let Some(tail) = path.strip_prefix("/owner/v1/task-queue/") {
            if let Some((task_id, query)) = tail.split_once("/events?limit=") {
                if !valid_task_queue_id(task_id) {
                    return false;
                }
                if let Some((limit, offset)) = query.split_once("&offset=") {
                    if offset.contains('&')
                        || !limit.bytes().all(|byte| byte.is_ascii_digit())
                        || !offset.bytes().all(|byte| byte.is_ascii_digit())
                    {
                        return false;
                    }
                    return limit
                        .parse::<u32>()
                        .is_ok_and(|value| (1..=100).contains(&value))
                        && offset.parse::<u32>().is_ok_and(|value| value <= 1000);
                }
                return false;
            }
            if let Some(task_id) = tail.strip_suffix("/events") {
                return valid_task_queue_id(task_id);
            }
            return valid_task_queue_id(tail);
        }
    }
    if method == "POST" {
        if let Some(tail) = path.strip_prefix("/owner/v1/task-queue/") {
            if let Some(task_id) = tail.strip_suffix("/cancel") {
                return valid_task_queue_id(task_id);
            }
            if let Some(task_id) = tail.strip_suffix("/retry") {
                return valid_task_queue_id(task_id);
            }
        }
    }
    false
}

const MODEL_ENVIRONMENT_KEYS: [&str; 3] = [
    "GLAFIRA_LLAMA_CPP_URL",
    "GLAFIRA_LLAMA_CPP_MODEL",
    "GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct ModelEnvironment {
    url: String,
    model: String,
    timeout_seconds: String,
}

impl ModelEnvironment {
    pub(crate) fn from_settings(
        enabled: bool,
        port: u16,
        model: &str,
        timeout: u16,
    ) -> Result<Option<Self>, String> {
        let parsed = Self::from_lookup(|name| match name {
            "GLAFIRA_LLAMA_CPP_URL" => Some(OsString::from(format!("http://127.0.0.1:{port}"))),
            "GLAFIRA_LLAMA_CPP_MODEL" => Some(OsString::from(model)),
            "GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS" => Some(OsString::from(timeout.to_string())),
            _ => None,
        })?;
        if enabled {
            Ok(parsed)
        } else {
            Ok(None)
        }
    }

    fn from_lookup(
        mut lookup: impl FnMut(&str) -> Option<OsString>,
    ) -> Result<Option<Self>, String> {
        let values = MODEL_ENVIRONMENT_KEYS.map(|name| lookup(name));
        if values.iter().all(Option::is_none) {
            return Ok(None);
        }
        let mut values = values.into_iter();
        let url = values
            .next()
            .flatten()
            .and_then(|value| value.into_string().ok())
            .ok_or_else(|| "Local model URL configuration is invalid".to_string())?;
        let model = values
            .next()
            .flatten()
            .and_then(|value| value.into_string().ok())
            .unwrap_or_else(|| "local-model".to_string());
        let timeout_seconds = values
            .next()
            .flatten()
            .and_then(|value| value.into_string().ok())
            .unwrap_or_else(|| "120".to_string());

        let Some(port_and_path) = url.strip_prefix("http://127.0.0.1:") else {
            return Err("Local model URL must use IPv4 loopback".to_string());
        };
        let (port, path) = match port_and_path.split_once('/') {
            Some((port, path)) => (port, path),
            None => (port_and_path, ""),
        };
        let port = port
            .parse::<u16>()
            .map_err(|_| "Local model URL port is invalid".to_string())?;
        if port == 0 || !matches!(path, "" | "v1") {
            return Err("Local model URL path or port is invalid".to_string());
        }
        if model.is_empty()
            || model.len() > 128
            || !model.bytes().enumerate().all(|(index, byte)| {
                byte.is_ascii_alphanumeric() || (index > 0 && b"._:/-".contains(&byte))
            })
        {
            return Err("Local model identifier is invalid".to_string());
        }
        let timeout = timeout_seconds
            .parse::<u16>()
            .map_err(|_| "Local model timeout is invalid".to_string())?;
        if !(1..=600).contains(&timeout) {
            return Err("Local model timeout is outside the permitted range".to_string());
        }
        Ok(Some(Self {
            url: format!("http://127.0.0.1:{port}"),
            model,
            timeout_seconds: timeout.to_string(),
        }))
    }

    fn apply_to(&self, command: &mut Command) {
        command
            .env("GLAFIRA_LLAMA_CPP_URL", &self.url)
            .env("GLAFIRA_LLAMA_CPP_MODEL", &self.model)
            .env("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS", &self.timeout_seconds);
    }
}

fn model_environment_for_start(
    lookup: impl FnMut(&str) -> Option<OsString>,
) -> Option<ModelEnvironment> {
    match ModelEnvironment::from_lookup(lookup) {
        Ok(environment) => environment,
        Err(_) => {
            eprintln!(
                "Optional local model disabled because its explicit configuration was rejected"
            );
            None
        }
    }
}

fn bridge_environment_for_start(
    data_dir: &Path,
    lookup: impl FnMut(&str) -> Option<OsString>,
) -> Result<Option<BridgeEnvironment>, String> {
    match BridgeEnvironment::from_manifest(data_dir) {
        Ok(Some(persisted)) => Ok(persisted),
        Ok(None) => BridgeEnvironment::from_lookup(lookup),
        Err(error) => {
            // Bridge is optional in Stage 1. Reject persisted configuration without
            // allowing environment fallback to re-enable an untrusted Bridge.
            eprintln!(
                "Optional Bridge disabled because its persisted TLS configuration was rejected: {error}"
            );
            Ok(None)
        }
    }
}

impl CoreSupervisor {
    pub fn start(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
    ) -> Result<Self, String> {
        let bridge_environment =
            bridge_environment_for_start(data_dir, |name| std::env::var_os(name))?;
        Self::start_with_bridge_environment(executable, data_dir, cancellation, bridge_environment)
    }

    pub(crate) fn start_with_bridge_environment(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
        bridge_environment: Option<BridgeEnvironment>,
    ) -> Result<Self, String> {
        let model_environment = model_environment_for_start(|name| std::env::var_os(name));
        Self::start_with_configuration(
            executable,
            data_dir,
            cancellation,
            bridge_environment,
            model_environment,
        )
    }

    pub(crate) fn start_with_model_environment(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
        model_environment: Option<ModelEnvironment>,
    ) -> Result<Self, String> {
        let bridge_environment =
            bridge_environment_for_start(data_dir, |name| std::env::var_os(name))?;
        Self::start_with_configuration(
            executable,
            data_dir,
            cancellation,
            bridge_environment,
            model_environment,
        )
    }

    fn start_with_configuration(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
        bridge_environment: Option<BridgeEnvironment>,
        model_environment: Option<ModelEnvironment>,
    ) -> Result<Self, String> {
        if cancellation.load(Ordering::Acquire) {
            return Err("Core Lite startup was cancelled".to_string());
        }
        if !executable.is_file() {
            return Err(format!(
                "Core Lite executable is missing: {}",
                executable.display()
            ));
        }
        fs::create_dir_all(data_dir)
            .map_err(|error| format!("cannot create Core Lite data directory: {error}"))?;

        let log_path = data_dir.join("core-lite.stderr.log");
        let setup_token = generate_setup_token()?;
        let bridge_secret = generate_setup_token()?;
        let mut command = Command::new(executable);
        command
            .current_dir(data_dir)
            .env_clear()
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .env("GLAFIRA_CORE_PROFILE", "local")
            .env("GLAFIRA_CORE_HOST", LOOPBACK_HOST)
            .env("GLAFIRA_CORE_PORT", "0")
            .env("GLAFIRA_DATA_DIR", data_dir)
            .env("GLAFIRA_CORE_BOOTSTRAP_STDIN", "1");

        if let Some(model_environment) = model_environment.as_ref() {
            model_environment.apply_to(&mut command);
        }

        if let Some(bridge_environment) = bridge_environment.as_ref() {
            bridge_environment.apply_to(&mut command);
        }

        // Do not pass the desktop process's arbitrary environment or credentials
        // into Core. Only the explicit Bridge/model allowlists above and Windows
        // system/temporary-directory values required by the bundled executable are forwarded.
        for name in ["SystemRoot", "WINDIR"] {
            if let Some(value) = std::env::var_os(name) {
                command.env(name, value);
            }
        }
        let temp_dir = std::env::temp_dir();
        command.env("TEMP", &temp_dir).env("TMP", &temp_dir);

        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000); // CREATE_NO_WINDOW
        }

        let mut child = command
            .spawn()
            .map_err(|error| format!("cannot start Core Lite: {error}"))?;

        #[cfg(windows)]
        let process_job = match WindowsProcessJob::assign(&child) {
            Ok(job) => job,
            Err(error) => {
                terminate(&mut child);
                return Err(error);
            }
        };

        let mut setup_stdin = match child.stdin.take() {
            Some(stdin) => stdin,
            None => {
                terminate(&mut child);
                return Err("Core Lite setup-token pipe was not created".to_string());
            }
        };
        if setup_stdin
            .write_all(setup_token.as_bytes())
            .and_then(|_| setup_stdin.write_all(b"\n"))
            .and_then(|_| setup_stdin.write_all(bridge_secret.as_bytes()))
            .and_then(|_| setup_stdin.write_all(b"\n"))
            .is_err()
        {
            drop(setup_stdin);
            terminate(&mut child);
            return Err("cannot deliver ephemeral Core bootstrap secrets".to_string());
        }
        drop(setup_stdin);

        let stdout = match child.stdout.take() {
            Some(stdout) => stdout,
            None => {
                terminate(&mut child);
                return Err("Core Lite stdout pipe was not created".to_string());
            }
        };
        let stderr = match child.stderr.take() {
            Some(stderr) => stderr,
            None => {
                terminate(&mut child);
                return Err("Core Lite stderr pipe was not created".to_string());
            }
        };

        let stderr_log_path = log_path.clone();
        let mut stderr_reader = Some(thread::spawn(move || {
            drain_stderr(stderr, stderr_log_path);
        }));

        let (sender, receiver) = mpsc::channel();
        let mut stdout_reader = Some(thread::spawn(move || {
            let mut reader = BufReader::new(stdout);
            let mut line = String::new();
            let result = reader
                .read_line(&mut line)
                .map(|_| line)
                .map_err(|error| error.to_string());
            let _ = sender.send(result);

            // Keep draining stdout after the startup record. A verbose child must
            // never block on a full pipe while the supervisor probes readiness.
            let _ = io::copy(&mut reader, &mut io::sink());
        }));

        let startup_deadline = Instant::now() + STARTUP_TIMEOUT;
        let startup_line = loop {
            if cancellation.load(Ordering::Acquire) {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(
                    "Core Lite startup was cancelled".to_string(),
                    &log_path,
                ));
            }
            let remaining = startup_deadline.saturating_duration_since(Instant::now());
            if remaining.is_zero() {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(
                    "Core Lite startup record timed out".to_string(),
                    &log_path,
                ));
            }
            match receiver.recv_timeout(remaining.min(Duration::from_millis(100))) {
                Ok(Ok(line)) => break line,
                Ok(Err(error)) => {
                    stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                    return Err(with_log(
                        format!("cannot read Core Lite startup record: {error}"),
                        &log_path,
                    ));
                }
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => {
                    stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                    return Err(with_log(
                        "Core Lite startup reader disconnected".to_string(),
                        &log_path,
                    ));
                }
            }
        };

        if startup_line.trim().is_empty() {
            stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
            return Err(with_log(
                "Core Lite exited without a startup record".to_string(),
                &log_path,
            ));
        }

        let port = match parse_bound_port(&startup_line) {
            Ok(port) => port,
            Err(error) => {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(error, &log_path));
            }
        };

        if cancellation.load(Ordering::Acquire) {
            stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
            return Err(with_log(
                "Core Lite startup was cancelled after its bind announcement".to_string(),
                &log_path,
            ));
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(
                    format!("Core Lite exited after bind announcement: {status}"),
                    &log_path,
                ));
            }
            Err(error) => {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(
                    format!("cannot inspect Core Lite after bind announcement: {error}"),
                    &log_path,
                ));
            }
            Ok(None) => {}
        }

        Ok(Self {
            child,
            address: SocketAddr::from(([127, 0, 0, 1], port)),
            executable: executable.to_path_buf(),
            data_dir: data_dir.to_path_buf(),
            cancellation,
            bridge_environment,
            model_environment,
            setup_token: Some(setup_token),
            bridge_secret,
            #[cfg(test)]
            endpoint: format!("http://{LOOPBACK_HOST}:{port}"),
            stdout_reader,
            stderr_reader,
            log_path,
            shutdown_complete: false,
            #[cfg(windows)]
            _process_job: process_job,
        })
    }

    #[cfg(test)]
    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    pub fn address(&self) -> SocketAddr {
        self.address
    }

    pub fn executable_path(&self) -> &Path {
        &self.executable
    }

    pub(crate) fn data_dir(&self) -> &Path {
        &self.data_dir
    }

    pub(crate) fn bridge_environment(&self) -> Option<BridgeEnvironment> {
        self.bridge_environment.clone()
    }

    pub fn take_setup_token(&mut self) -> Option<Secret> {
        self.setup_token.take()
    }

    pub fn request(
        &mut self,
        method: &str,
        path: &str,
        setup_token: Option<&[u8]>,
        session_token: Option<&[u8]>,
        body: Option<&[u8]>,
        idempotency_key: Option<&[u8]>,
    ) -> Result<CoreHttpResponse, String> {
        request_core_inner(
            self.address,
            Some(&mut self.child),
            self.bridge_secret.as_bytes(),
            method,
            path,
            setup_token,
            session_token,
            body,
            idempotency_key,
            request_limits_for_path(path),
            None,
        )
    }

    /// Snapshot only the local endpoint and per-process proof secret. A long
    /// inference request must not hold the supervisor mutex for up to 600s;
    /// the challenge on the same socket authenticates the exact child instance.
    pub fn model_request_context(&mut self) -> Result<CoreRequestContext, String> {
        if !matches!(self.child.try_wait(), Ok(None)) {
            return Err("Core Lite process is no longer running".to_string());
        }
        Ok(CoreRequestContext {
            address: self.address,
            bridge_secret: Secret::new(self.bridge_secret.as_bytes().to_vec()),
        })
    }

    pub fn is_running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub fn is_ready(&mut self) -> bool {
        self.is_running() && health_ready(self.address)
    }

    pub(crate) fn is_bridge_ready(&mut self) -> bool {
        self.is_running()
            && self
                .bridge_environment
                .as_ref()
                .map_or(true, |environment| {
                    health_bridge_ready(self.address) && bridge_listener_ready(environment)
                })
    }

    /// Stop the current child and start a fresh Core Lite process with the
    /// supervisor's original executable, data directory and cancellation guard.
    ///
    /// The caller is responsible for updating the explicit Bridge environment
    /// before invoking this method. If startup fails, the child remains stopped
    /// and the caller may restore its previous Bridge configuration and retry.
    pub fn restart(&mut self) -> Result<(), String> {
        self.restart_with_bridge_environment(self.bridge_environment.clone())
    }

    /// Restart Core Lite with a newly validated local Model Router configuration.
    /// The previous adapter environment is restored if the replacement is not ready.
    pub(crate) fn restart_with_model_environment(
        &mut self,
        model_environment: Option<ModelEnvironment>,
    ) -> Result<(), String> {
        let executable = self.executable.clone();
        let data_dir = self.data_dir.clone();
        let cancellation = Arc::clone(&self.cancellation);
        let bridge_environment = self.bridge_environment.clone();
        let require_bridge_ready = bridge_environment.is_some() && self.is_bridge_ready();
        let previous_model_environment = self.model_environment.clone();
        if !self.shutdown() {
            return Err("Core Lite did not exit within the bounded shutdown deadline; Model Router restart aborted".to_string());
        }

        match Self::start_ready(
            &executable,
            &data_dir,
            Arc::clone(&cancellation),
            bridge_environment.clone(),
            model_environment,
            bridge_environment.is_some(),
        ) {
            Ok(replacement) => {
                *self = replacement;
                Ok(())
            }
            Err(restart_error) if cancellation.load(Ordering::Acquire) => Err(restart_error),
            Err(restart_error) => match Self::start_ready(
                &executable,
                &data_dir,
                Arc::clone(&cancellation),
                bridge_environment,
                previous_model_environment,
                require_bridge_ready,
            ) {
                Ok(restored) => {
                    *self = restored;
                    Err(format!(
                        "Core Lite Model Router restart failed; previous configuration was restored: {restart_error}"
                    ))
                }
                Err(rollback_error) => Err(format!(
                    "Core Lite Model Router restart failed and previous configuration could not be restored: {restart_error}; rollback: {rollback_error}"
                )),
            },
        }
    }

    /// Replace the active executable/data generation only after the caller has
    /// staged and verified both candidate paths. The old paths remain untouched.
    /// If candidate startup/readiness fails, restore the previous executable/data
    /// generation before returning the candidate error.
    pub fn replace_generation(
        &mut self,
        candidate_executable: &Path,
        candidate_data_dir: &Path,
        expected_sha256: &str,
    ) -> Result<(), String> {
        if !candidate_executable.is_absolute() || !candidate_data_dir.is_absolute() {
            return Err("Core Lite candidate paths must be absolute".to_string());
        }
        if expected_sha256.len() != 64
            || !expected_sha256
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("Core Lite candidate digest is invalid".to_string());
        }
        let candidate_executable = validate_update_candidate_path(candidate_executable, false)?;
        let candidate_data_dir = validate_update_candidate_path(candidate_data_dir, true)?;
        let previous_executable = self
            .executable
            .canonicalize()
            .map_err(|_| "Previous Core Lite executable is unavailable".to_string())?;
        let previous_data_dir = self
            .data_dir
            .canonicalize()
            .map_err(|_| "Previous Core Lite data generation is unavailable".to_string())?;
        if candidate_executable == previous_executable || candidate_data_dir == previous_data_dir {
            return Err("Core Lite candidate must use a separate generation".to_string());
        }
        if hash_update_candidate(&candidate_executable)? != expected_sha256 {
            return Err("Core Lite candidate digest verification failed".to_string());
        }
        let cancellation = Arc::clone(&self.cancellation);
        let bridge_environment = self.bridge_environment.clone();
        let model_environment = self.model_environment.clone();
        let require_bridge_ready = bridge_environment.is_some() && self.is_bridge_ready();
        if !self.shutdown() {
            return Err(
                "Core Lite did not exit within the bounded shutdown deadline; replacement aborted"
                    .to_string(),
            );
        }

        let digest_matches = hash_update_candidate(&candidate_executable)
            .map(|digest| digest == expected_sha256)
            .unwrap_or(false);
        if !digest_matches {
            return match Self::start_ready(
                &previous_executable,
                &previous_data_dir,
                Arc::clone(&cancellation),
                bridge_environment.clone(),
                model_environment.clone(),
                require_bridge_ready,
            ) {
                Ok(restored) => {
                    *self = restored;
                    Err("Core Lite candidate digest changed before startup; previous generation restored".to_string())
                }
                Err(rollback_error) => Err(format!(
                    "Core Lite candidate digest changed before startup and previous generation could not be restored: {rollback_error}"
                )),
            };
        }

        match Self::start_ready(
            &candidate_executable,
            &candidate_data_dir,
            Arc::clone(&cancellation),
            bridge_environment.clone(),
            model_environment.clone(),
            bridge_environment.is_some(),
        ) {
            Ok(replacement) => {
                *self = replacement;
                Ok(())
            }
            Err(candidate_error) if cancellation.load(Ordering::Acquire) => Err(candidate_error),
            Err(candidate_error) => match Self::start_ready(
                &previous_executable,
                &previous_data_dir,
                Arc::clone(&cancellation),
                bridge_environment,
                model_environment,
                require_bridge_ready,
            ) {
                Ok(restored) => {
                    *self = restored;
                    Err(format!(
                        "Core Lite candidate failed; previous generation restored: {candidate_error}"
                    ))
                }
                Err(rollback_error) => Err(format!(
                    "Core Lite candidate failed and previous generation could not be restored: {candidate_error}; rollback: {rollback_error}"
                )),
            },
        }
    }

    /// Recover an unexpectedly exited Core exactly once without the normal
    /// Bridge-configuration rollback path. A rollback would start a second
    /// process and could be torn down by the caller after the original error.
    pub fn restart_after_unexpected_exit(&mut self) -> Result<(), String> {
        let executable = self.executable.clone();
        let data_dir = self.data_dir.clone();
        let cancellation = Arc::clone(&self.cancellation);
        let bridge_environment = self.bridge_environment.clone();
        let model_environment = self.model_environment.clone();
        if !self.shutdown() {
            return Err("Previous Core Lite process did not exit within the bounded shutdown deadline; recovery aborted".to_string());
        }

        let replacement = Self::start_ready(
            &executable,
            &data_dir,
            cancellation,
            bridge_environment.clone(),
            model_environment,
            bridge_environment.is_some(),
        )?;
        *self = replacement;
        Ok(())
    }

    fn start_ready(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
        bridge_environment: Option<BridgeEnvironment>,
        model_environment: Option<ModelEnvironment>,
        require_bridge_ready: bool,
    ) -> Result<Self, String> {
        let mut replacement = Self::start_with_configuration(
            executable,
            data_dir,
            Arc::clone(&cancellation),
            bridge_environment,
            model_environment,
        )?;
        let readiness_deadline = Instant::now() + STARTUP_TIMEOUT;
        loop {
            if cancellation.load(Ordering::Acquire) {
                replacement.shutdown();
                return Err("Core Lite restart was cancelled".to_string());
            }
            if replacement.is_ready() && (!require_bridge_ready || replacement.is_bridge_ready()) {
                return Ok(replacement);
            }
            if !replacement.is_running() {
                let diagnostic = replacement.diagnostic();
                replacement.shutdown();
                return Err(diagnostic);
            }
            if Instant::now() >= readiness_deadline {
                let diagnostic = replacement.diagnostic();
                replacement.shutdown();
                return Err(format!(
                    "Core Lite restart readiness timed out: {diagnostic}"
                ));
            }
            thread::sleep(Duration::from_millis(100));
        }
    }

    pub(crate) fn restart_with_bridge_environment(
        &mut self,
        bridge_environment: Option<BridgeEnvironment>,
    ) -> Result<(), String> {
        let executable = self.executable.clone();
        let data_dir = self.data_dir.clone();
        let cancellation = Arc::clone(&self.cancellation);
        let previous_bridge_environment = self.bridge_environment.clone();
        let model_environment = self.model_environment.clone();
        let previous_bridge_ready = self.is_bridge_ready();
        if !self.shutdown() {
            return Err("Core Lite did not exit within the bounded shutdown deadline; Bridge restart aborted".to_string());
        }

        match Self::start_ready(
            &executable,
            &data_dir,
            Arc::clone(&cancellation),
            bridge_environment.clone(),
            model_environment.clone(),
            bridge_environment.is_some(),
        ) {
            Ok(replacement) => {
                *self = replacement;
                Ok(())
            }
            Err(restart_error) if cancellation.load(Ordering::Acquire) => Err(restart_error),
            Err(restart_error) => {
                match Self::start_ready(
                    &executable,
                    &data_dir,
                    Arc::clone(&cancellation),
                    previous_bridge_environment,
                    model_environment,
                    previous_bridge_ready,
                ) {
                    Ok(restored) => {
                        *self = restored;
                        Err(format!(
                            "Core Lite restart failed; previous Bridge configuration was restored: {restart_error}"
                        ))
                    }
                    Err(rollback_error) => Err(format!(
                        "Core Lite restart failed and previous configuration could not be restored: {restart_error}; rollback: {rollback_error}"
                    )),
                }
            }
        }
    }

    pub fn shutdown(&mut self) -> bool {
        if self.shutdown_complete {
            return true;
        }
        let deadline = Instant::now() + GRACEFUL_SHUTDOWN_TIMEOUT;
        let accepted = request_core_inner(
            self.address,
            Some(&mut self.child),
            self.bridge_secret.as_bytes(),
            "POST",
            SHUTDOWN_PATH,
            None,
            None,
            None,
            None,
            RequestLimits::shutdown(),
            None,
        )
        .is_ok_and(|response| response.status == 202);

        let mut exited = matches!(self.child.try_wait(), Ok(Some(_)));
        if accepted && !exited {
            exited = wait_for_child_exit(&mut self.child, deadline);
        }
        if !exited {
            eprintln!(
                "GLAFIRA Core shutdown: graceful request unavailable or deadline exceeded; escalating"
            );
            #[cfg(windows)]
            {
                let _ = self._process_job.terminate();
                let _ = self.child.kill();
            }
            #[cfg(not(windows))]
            let _ = self.child.kill();
            exited = wait_for_child_exit(&mut self.child, Instant::now() + Duration::from_secs(5));
        }

        if exited {
            eprintln!(
                "GLAFIRA Core shutdown: {}",
                if accepted {
                    "graceful"
                } else {
                    "already stopped or forced"
                }
            );
        } else {
            eprintln!("GLAFIRA Core shutdown: forced termination did not complete within bound");
        }
        join_reader_bounded(&mut self.stdout_reader, READER_JOIN_TIMEOUT);
        join_reader_bounded(&mut self.stderr_reader, READER_JOIN_TIMEOUT);

        if let Some(mut setup_token) = self.setup_token.take() {
            setup_token.clear();
        }
        self.bridge_secret.clear();
        self.shutdown_complete = exited;
        exited
    }

    pub fn diagnostic(&self) -> String {
        with_log(
            "Core Lite process is alive but its API is not ready; initialization may still be in progress".to_string(),
            &self.log_path,
        )
    }
}

impl Drop for CoreSupervisor {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn generate_setup_token() -> Result<Secret, String> {
    let mut random = [0_u8; 32];
    if let Err(error) = fill_random(&mut random) {
        for byte in &mut random {
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        compiler_fence(Ordering::SeqCst);
        return Err(error);
    }
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut token = Vec::with_capacity(random.len() * 2);
    for byte in &random {
        token.push(HEX[(byte >> 4) as usize]);
        token.push(HEX[(byte & 0x0f) as usize]);
    }
    for byte in &mut random {
        unsafe { std::ptr::write_volatile(byte, 0) };
    }
    compiler_fence(Ordering::SeqCst);
    Ok(Secret::new(token))
}

#[cfg(windows)]
fn fill_random(output: &mut [u8]) -> Result<(), String> {
    use windows_sys::Win32::Security::Cryptography::{
        BCryptGenRandom, BCRYPT_USE_SYSTEM_PREFERRED_RNG,
    };
    let status = unsafe {
        BCryptGenRandom(
            std::ptr::null_mut(),
            output.as_mut_ptr(),
            output.len() as u32,
            BCRYPT_USE_SYSTEM_PREFERRED_RNG,
        )
    };
    if status == 0 {
        Ok(())
    } else {
        Err("Windows cryptographic random generator failed".to_string())
    }
}

#[cfg(not(windows))]
fn fill_random(output: &mut [u8]) -> Result<(), String> {
    File::open("/dev/urandom")
        .and_then(|mut source| source.read_exact(output))
        .map_err(|_| "operating-system cryptographic random generator failed".to_string())
}

pub fn request_core(
    address: SocketAddr,
    bridge_secret: &[u8],
    method: &str,
    path: &str,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
) -> Result<CoreHttpResponse, String> {
    request_core_inner(
        address,
        None,
        bridge_secret,
        method,
        path,
        setup_token,
        session_token,
        body,
        idempotency_key,
        RequestLimits::standard(path),
        None,
    )
}

// JSON can expand each control byte in a 1 MiB model result to a six-byte
// \\u00XX escape. Keep the envelope bounded without rejecting a valid result.
const MODEL_GENERATION_RESPONSE_BODY_LIMIT: usize = 6 * 1024 * 1024 + 4096;
const SHARED_READ_RESPONSE_BODY_LIMIT: usize = 8 * 1024 * 1024 + 64 * 1024;

#[derive(Clone, Copy)]
struct RequestLimits {
    max_request_body_bytes: usize,
    max_response_body_bytes: usize,
    write_timeout: Duration,
    response_timeout: Duration,
    model_generation: bool,
}

impl RequestLimits {
    fn standard(path: &str) -> Self {
        Self {
            max_request_body_bytes: 16 * 1024,
            max_response_body_bytes: 16 * 1024,
            write_timeout: Duration::from_secs(4),
            response_timeout: response_timeout_for(path),
            model_generation: false,
        }
    }

    fn model_generation() -> Self {
        Self {
            max_request_body_bytes: 1024 * 1024,
            max_response_body_bytes: MODEL_GENERATION_RESPONSE_BODY_LIMIT,
            write_timeout: Duration::from_secs(15),
            response_timeout: Duration::from_secs(600),
            model_generation: true,
        }
    }

    fn shutdown() -> Self {
        Self {
            max_request_body_bytes: 0,
            max_response_body_bytes: 4 * 1024,
            write_timeout: Duration::from_secs(2),
            response_timeout: Duration::from_secs(4),
            model_generation: false,
        }
    }

    fn task_queue() -> Self {
        Self {
            max_request_body_bytes: 4 * 1024,
            max_response_body_bytes: 64 * 1024,
            write_timeout: Duration::from_secs(4),
            response_timeout: Duration::from_secs(7),
            model_generation: false,
        }
    }

    fn shared_read() -> Self {
        Self {
            max_request_body_bytes: 4 * 1024,
            max_response_body_bytes: SHARED_READ_RESPONSE_BODY_LIMIT,
            write_timeout: Duration::from_secs(4),
            response_timeout: Duration::from_secs(7),
            model_generation: false,
        }
    }
}

fn request_limits_for_path(path: &str) -> RequestLimits {
    let is_shared_read = ["/owner/v1/projects", "/owner/v1/tasks"]
        .iter()
        .any(|prefix| {
            path == *prefix
                || path
                    .strip_prefix(*prefix)
                    .is_some_and(|suffix| suffix.starts_with('?') || suffix.starts_with('/'))
        });
    if is_shared_read {
        RequestLimits::shared_read()
    } else {
        RequestLimits::standard(path)
    }
}

fn response_timeout_for(path: &str) -> Duration {
    if path == "/auth/setup" || path.starts_with("/auth/login") || path == "/auth/sessions/recover"
    {
        Duration::from_secs(40)
    } else {
        Duration::from_secs(4)
    }
}

fn request_core_inner(
    address: SocketAddr,
    expected_child: Option<&mut Child>,
    bridge_secret: &[u8],
    method: &str,
    path: &str,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
    limits: RequestLimits,
    cancelled: Option<&AtomicBool>,
) -> Result<CoreHttpResponse, String> {
    request_core_inner_with_progress(
        address,
        expected_child,
        bridge_secret,
        method,
        path,
        setup_token,
        session_token,
        body,
        idempotency_key,
        limits,
        cancelled,
        None,
    )
}

fn request_core_inner_with_progress(
    address: SocketAddr,
    mut expected_child: Option<&mut Child>,
    bridge_secret: &[u8],
    method: &str,
    path: &str,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
    limits: RequestLimits,
    cancelled: Option<&AtomicBool>,
    request_sent: Option<&AtomicBool>,
) -> Result<CoreHttpResponse, String> {
    const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
    const REQUEST_TIMEOUT: Duration = Duration::from_secs(4);

    if !address.ip().is_loopback()
        || !matches!(method, "GET" | "POST")
        || !path.starts_with('/')
        || path.contains('\r')
        || path.contains('\n')
        || path.contains(' ')
    {
        return Err("invalid local Core request".to_string());
    }
    if bridge_secret.len() != 64 || !bridge_secret.iter().all(u8::is_ascii_hexdigit) {
        return Err("Core bridge authentication is unavailable".to_string());
    }
    let is_shutdown_request = method == "POST" && path == SHUTDOWN_PATH;
    if path == SHUTDOWN_PATH
        && (!is_shutdown_request
            || expected_child.is_none()
            || setup_token.is_some()
            || session_token.is_some()
            || body.is_some()
            || idempotency_key.is_some())
    {
        return Err("invalid supervised Core shutdown request".to_string());
    }
    if limits.model_generation
        && (method != "POST"
            || path != "/owner/v1/model/generate"
            || setup_token.is_some()
            || session_token.is_none()
            || idempotency_key.is_some())
    {
        return Err("invalid local model-generation request".to_string());
    }
    if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
        return Err("Model generation was cancelled".to_string());
    }
    let validate_token = |token: &[u8]| {
        !token.is_empty()
            && token
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || *byte == b'-' || *byte == b'_')
    };
    if setup_token.is_some_and(|token| !validate_token(token))
        || session_token.is_some_and(|token| !validate_token(token))
        || idempotency_key
            .is_some_and(|key| key.len() < 16 || key.len() > 128 || !validate_token(key))
    {
        return Err("invalid local Core credential format".to_string());
    }
    if body.is_some_and(|value| value.len() > limits.max_request_body_bytes) {
        return Err("local Core request body is too large".to_string());
    }
    if let Some(child) = expected_child.as_deref_mut() {
        if !matches!(child.try_wait(), Ok(None)) {
            return Err("Core Lite process is no longer running".to_string());
        }
    }

    let stream = TcpStream::connect_timeout(&address, CONNECT_TIMEOUT)
        .map_err(|_| "Core Lite is unavailable".to_string())?;
    if let Some(child) = expected_child.as_deref_mut() {
        if !matches!(child.try_wait(), Ok(None)) {
            return Err("Core Lite process is no longer running".to_string());
        }
    }
    stream
        .set_write_timeout(Some(REQUEST_TIMEOUT))
        .map_err(|_| "cannot configure Core Lite write timeout".to_string())?;
    // Keep only one unread byte internally so a bearer response is not copied
    // into a second, long-lived BufReader allocation.
    let mut reader = BufReader::with_capacity(1, stream);

    // Prove that the listener is the supervised Core process before sending
    // any setup, password or bearer credential. The proof is verified on this
    // same TCP connection, so a replacement listener cannot take over between
    // the identity check and the credential-bearing request.
    let nonce = generate_random_secret(32)?;
    let nonce_hex = hex_encode(nonce.as_bytes());
    let challenge_path = if is_shutdown_request {
        format!("/internal/bridge/shutdown/challenge?nonce={nonce_hex}")
    } else {
        format!("/internal/bridge/challenge?nonce={nonce_hex}")
    };
    if is_shutdown_request {
        let mut authenticator = Hmac::<Sha256>::new_from_slice(bridge_secret)
            .map_err(|_| "Core bridge authentication is unavailable".to_string())?;
        authenticator.update(b"GET\n/internal/bridge/shutdown/challenge\n");
        authenticator.update(nonce.as_bytes());
        let mut challenge_request_proof =
            Secret::new(hex_encode(&authenticator.finalize().into_bytes()).into_bytes());
        write_http_shutdown_challenge_request(
            reader.get_mut(),
            address,
            challenge_path.as_bytes(),
            nonce_hex.as_bytes(),
            challenge_request_proof.as_bytes(),
        )?;
        challenge_request_proof.clear();
    } else {
        write_http_request(
            reader.get_mut(),
            address,
            "GET",
            &challenge_path,
            false,
            None,
            None,
            None,
            None,
        )?;
    }
    let challenge = read_http_response_with_limits(
        &mut reader,
        Instant::now() + REQUEST_TIMEOUT,
        16 * 1024,
        cancelled,
    )?;
    if challenge.status != 200 {
        return Err("Core Lite process identity verification failed".to_string());
    }
    let challenge_payload: serde_json::Value = serde_json::from_slice(&challenge.body)
        .map_err(|_| "Core Lite process identity proof was malformed".to_string())?;
    let proof_text = challenge_payload
        .get("proof")
        .and_then(serde_json::Value::as_str)
        .ok_or_else(|| "Core Lite process identity proof was missing".to_string())?;
    let proof = decode_hex(proof_text)
        .filter(|value| value.len() == 32)
        .ok_or_else(|| "Core Lite process identity proof was invalid".to_string())?;
    let mut verifier = Hmac::<Sha256>::new_from_slice(bridge_secret)
        .map_err(|_| "Core bridge authentication is unavailable".to_string())?;
    verifier.update(nonce.as_bytes());
    verifier
        .verify_slice(&proof)
        .map_err(|_| "Core Lite process identity verification failed".to_string())?;

    if let Some(child) = expected_child.as_deref_mut() {
        if !matches!(child.try_wait(), Ok(None)) {
            return Err("Core Lite process is no longer running".to_string());
        }
    }
    if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
        return Err("Model generation was cancelled".to_string());
    }

    reader
        .get_ref()
        .set_write_timeout(Some(limits.write_timeout))
        .map_err(|_| "cannot configure Core Lite write timeout".to_string())?;
    let write_deadline = Instant::now() + limits.write_timeout;
    if is_shutdown_request {
        let mut authenticator = Hmac::<Sha256>::new_from_slice(bridge_secret)
            .map_err(|_| "Core bridge authentication is unavailable".to_string())?;
        authenticator.update(b"POST\n/internal/bridge/shutdown\n");
        authenticator.update(nonce.as_bytes());
        let mut shutdown_proof =
            Secret::new(hex_encode(&authenticator.finalize().into_bytes()).into_bytes());
        write_http_shutdown_request(
            reader.get_mut(),
            address,
            nonce_hex.as_bytes(),
            shutdown_proof.as_bytes(),
            write_deadline,
        )?;
        shutdown_proof.clear();
    } else {
        write_http_request_with_options(
            reader.get_mut(),
            address,
            method,
            path,
            true,
            setup_token,
            session_token,
            body,
            idempotency_key,
            limits.max_request_body_bytes,
            Some(write_deadline),
            cancelled,
        )?;
    }
    if let Some(request_sent) = request_sent {
        request_sent.store(true, Ordering::Release);
    }
    if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
        return Err("Model generation was cancelled".to_string());
    }
    let response = read_http_response_with_limits(
        &mut reader,
        Instant::now() + limits.response_timeout,
        limits.max_response_body_bytes,
        cancelled,
    );
    if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
        if let Ok(mut completed) = response {
            zeroize_bytes(&mut completed.body);
        }
        return Err("Model generation was cancelled".to_string());
    }
    response
}

fn write_http_request(
    stream: &mut TcpStream,
    address: SocketAddr,
    method: &str,
    path: &str,
    close_connection: bool,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
) -> Result<(), String> {
    write_http_request_with_limit(
        stream,
        address,
        method,
        path,
        close_connection,
        setup_token,
        session_token,
        body,
        idempotency_key,
        16 * 1024,
    )
}

fn write_http_shutdown_challenge_request(
    stream: &mut TcpStream,
    address: SocketAddr,
    path: &[u8],
    nonce_hex: &[u8],
    request_proof_hex: &[u8],
) -> Result<(), String> {
    if !address.ip().is_loopback()
        || !path.starts_with(b"/internal/bridge/shutdown/challenge?nonce=")
        || nonce_hex.len() != 64
        || request_proof_hex.len() != 64
        || !nonce_hex.iter().all(u8::is_ascii_hexdigit)
        || !request_proof_hex.iter().all(u8::is_ascii_hexdigit)
    {
        return Err("invalid supervised Core shutdown challenge".to_string());
    }
    let mut request = Secret::new(Vec::with_capacity(512));
    request.0.extend_from_slice(b"GET ");
    request.0.extend_from_slice(path);
    request
        .0
        .extend_from_slice(b" HTTP/1.1\r\nHost: 127.0.0.1:");
    request
        .0
        .extend_from_slice(address.port().to_string().as_bytes());
    request.0.extend_from_slice(
        b"\r\nConnection: keep-alive\r\nContent-Length: 0\r\nX-GLAFIRA-Bridge-Shutdown-Request: ",
    );
    request.0.extend_from_slice(request_proof_hex);
    request.0.extend_from_slice(b"\r\n\r\n");
    write_request_bytes(
        stream,
        request.as_bytes(),
        Some(Instant::now() + Duration::from_secs(4)),
        None,
    )
}

fn write_http_shutdown_request(
    stream: &mut TcpStream,
    address: SocketAddr,
    nonce_hex: &[u8],
    proof_hex: &[u8],
    deadline: Instant,
) -> Result<(), String> {
    if !address.ip().is_loopback()
        || nonce_hex.len() != 64
        || proof_hex.len() != 64
        || !nonce_hex.iter().all(u8::is_ascii_hexdigit)
        || !proof_hex.iter().all(u8::is_ascii_hexdigit)
    {
        return Err("invalid supervised Core shutdown authentication".to_string());
    }
    let mut request = Secret::new(Vec::with_capacity(512));
    request.0.extend_from_slice(b"POST ");
    request.0.extend_from_slice(SHUTDOWN_PATH.as_bytes());
    request
        .0
        .extend_from_slice(b" HTTP/1.1\r\nHost: 127.0.0.1:");
    request
        .0
        .extend_from_slice(address.port().to_string().as_bytes());
    request.0.extend_from_slice(
        b"\r\nConnection: close\r\nContent-Length: 0\r\nX-GLAFIRA-Bridge-Shutdown-Nonce: ",
    );
    request.0.extend_from_slice(nonce_hex);
    request
        .0
        .extend_from_slice(b"\r\nX-GLAFIRA-Bridge-Shutdown-Proof: ");
    request.0.extend_from_slice(proof_hex);
    request.0.extend_from_slice(b"\r\n\r\n");
    write_request_bytes(stream, request.as_bytes(), Some(deadline), None)
}

fn write_http_request_with_options(
    stream: &mut TcpStream,
    address: SocketAddr,
    method: &str,
    path: &str,
    close_connection: bool,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
    max_body_bytes: usize,
    deadline: Option<Instant>,
    cancelled: Option<&AtomicBool>,
) -> Result<(), String> {
    if !address.ip().is_loopback()
        || !matches!(method, "GET" | "POST")
        || !path.starts_with('/')
        || path.contains('\r')
        || path.contains('\n')
        || path.contains(' ')
    {
        return Err("invalid local Core request".to_string());
    }
    let validate_token = |token: &[u8]| {
        !token.is_empty()
            && token
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || *byte == b'-' || *byte == b'_')
    };
    if setup_token.is_some_and(|token| !validate_token(token))
        || session_token.is_some_and(|token| !validate_token(token))
    {
        return Err("invalid local Core credential format".to_string());
    }
    let body_bytes = body.unwrap_or_default();
    if body_bytes.len() > max_body_bytes {
        return Err("local Core request body is too large".to_string());
    }

    let mut request = Secret::new(Vec::with_capacity(512 + path.len()));
    request.0.extend_from_slice(method.as_bytes());
    request.0.extend_from_slice(b" ");
    request.0.extend_from_slice(path.as_bytes());
    request.0.extend_from_slice(b" HTTP/1.1\r\nHost: ");
    request.0.extend_from_slice(LOOPBACK_HOST.as_bytes());
    request.0.extend_from_slice(b":");
    request
        .0
        .extend_from_slice(address.port().to_string().as_bytes());
    if close_connection {
        request
            .0
            .extend_from_slice(b"\r\nConnection: close\r\nContent-Length: ");
    } else {
        request
            .0
            .extend_from_slice(b"\r\nConnection: keep-alive\r\nContent-Length: ");
    }
    request
        .0
        .extend_from_slice(body_bytes.len().to_string().as_bytes());
    request.0.extend_from_slice(b"\r\n");
    if body.is_some() {
        request
            .0
            .extend_from_slice(b"Content-Type: application/json\r\n");
    }
    if let Some(token) = setup_token {
        request.0.extend_from_slice(b"X-GLAFIRA-Setup-Token: ");
        request.0.extend_from_slice(token);
        request.0.extend_from_slice(b"\r\n");
    }
    if let Some(token) = session_token {
        request.0.extend_from_slice(b"Authorization: Bearer ");
        request.0.extend_from_slice(token);
        request.0.extend_from_slice(b"\r\n");
    }
    if let Some(key) = idempotency_key {
        request.0.extend_from_slice(b"Idempotency-Key: ");
        request.0.extend_from_slice(key);
        request.0.extend_from_slice(b"\r\n");
    }
    request.0.extend_from_slice(b"\r\n");
    write_request_bytes(stream, request.as_bytes(), deadline, cancelled)?;
    write_request_bytes(stream, body_bytes, deadline, cancelled)
}

fn write_http_request_with_limit(
    stream: &mut TcpStream,
    address: SocketAddr,
    method: &str,
    path: &str,
    close_connection: bool,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
    max_body_bytes: usize,
) -> Result<(), String> {
    write_http_request_with_options(
        stream,
        address,
        method,
        path,
        close_connection,
        setup_token,
        session_token,
        body,
        idempotency_key,
        max_body_bytes,
        None,
        None,
    )
}

fn write_request_bytes(
    stream: &mut TcpStream,
    mut bytes: &[u8],
    deadline: Option<Instant>,
    cancelled: Option<&AtomicBool>,
) -> Result<(), String> {
    let Some(deadline) = deadline else {
        return stream
            .write_all(bytes)
            .map_err(|_| "cannot send request to Core Lite".to_string());
    };
    while !bytes.is_empty() {
        if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
            return Err("Model generation was cancelled".to_string());
        }
        let remaining = deadline
            .checked_duration_since(Instant::now())
            .filter(|remaining| !remaining.is_zero())
            .ok_or_else(|| "Core Lite request write timed out".to_string())?;
        stream
            .set_write_timeout(Some(remaining.min(Duration::from_millis(200))))
            .map_err(|_| "cannot configure Core Lite write timeout".to_string())?;
        let chunk_len = bytes.len().min(16 * 1024);
        match stream.write(&bytes[..chunk_len]) {
            Ok(0) => return Err("cannot send request to Core Lite".to_string()),
            Ok(written) => bytes = &bytes[written..],
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
                ) =>
            {
                continue
            }
            Err(_) => return Err("cannot send request to Core Lite".to_string()),
        }
    }
    Ok(())
}
fn read_http_response(
    reader: &mut BufReader<TcpStream>,
    deadline: Instant,
) -> Result<CoreHttpResponse, String> {
    read_http_response_with_limits(reader, deadline, 16 * 1024, None)
}

fn read_http_response_with_limits(
    reader: &mut BufReader<TcpStream>,
    deadline: Instant,
    max_body_bytes: usize,
    cancelled: Option<&AtomicBool>,
) -> Result<CoreHttpResponse, String> {
    const MAX_HEADER_BYTES: usize = 8192;
    const MAX_LINE_BYTES: usize = 2048;

    let cancellation_error = || {
        if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
            "Model generation was cancelled".to_string()
        } else {
            "Core Lite response timed out or was malformed".to_string()
        }
    };
    let status_line = read_http_line(reader, deadline, MAX_LINE_BYTES, cancelled)
        .ok_or_else(cancellation_error)?;
    let status_text = std::str::from_utf8(&status_line)
        .map_err(|_| "Core Lite returned an invalid HTTP status line".to_string())?;
    let mut status_parts = status_text.trim_end().split_ascii_whitespace();
    let version = status_parts.next().unwrap_or_default();
    let status_text = status_parts.next().unwrap_or_default();
    let status = status_text
        .parse::<u16>()
        .ok()
        .filter(|value| (100..=599).contains(value) && status_text.len() == 3)
        .ok_or_else(|| "Core Lite returned an invalid HTTP status".to_string())?;
    if !matches!(version, "HTTP/1.0" | "HTTP/1.1") {
        return Err("Core Lite returned an unsupported HTTP version".to_string());
    }

    let mut header_bytes = status_line.len();
    let mut content_length = None;
    let mut transfer_encoding = false;
    loop {
        let line =
            read_http_line(reader, deadline, MAX_LINE_BYTES, cancelled).ok_or_else(|| {
                if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
                    "Model generation was cancelled".to_string()
                } else {
                    "Core Lite response headers are incomplete".to_string()
                }
            })?;
        header_bytes = header_bytes.saturating_add(line.len());
        if header_bytes > MAX_HEADER_BYTES {
            return Err("Core Lite response headers are too large".to_string());
        }
        if line == b"\r\n" {
            break;
        }
        let header = std::str::from_utf8(&line)
            .map_err(|_| "Core Lite returned an invalid response header".to_string())?;
        let (name, value) = header
            .trim_end()
            .split_once(':')
            .ok_or_else(|| "Core Lite returned a malformed response header".to_string())?;
        if name.eq_ignore_ascii_case("transfer-encoding") {
            transfer_encoding = true;
        }
        if name.eq_ignore_ascii_case("content-length") {
            if content_length.is_some() {
                return Err("Core Lite returned duplicate content lengths".to_string());
            }
            content_length = Some(
                value
                    .trim()
                    .parse::<usize>()
                    .map_err(|_| "Core Lite returned an invalid content length".to_string())?,
            );
        }
    }
    if transfer_encoding {
        return Err("Core Lite returned an unsupported transfer encoding".to_string());
    }
    let length = match content_length {
        Some(length) => length,
        None if status == 204 => 0,
        None => return Err("Core Lite response omitted content length".to_string()),
    };
    if length > max_body_bytes {
        return Err("Core Lite response body is too large".to_string());
    }
    let response_body = read_http_bytes(reader, deadline, length, cancelled).ok_or_else(|| {
        if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
            "Model generation was cancelled".to_string()
        } else {
            "Core Lite response body is incomplete".to_string()
        }
    })?;
    Ok(CoreHttpResponse {
        status,
        body: response_body,
    })
}

pub(crate) fn generate_random_secret(length: usize) -> Result<Secret, String> {
    let mut bytes = vec![0_u8; length];
    if let Err(error) = fill_random(&mut bytes) {
        for byte in &mut bytes {
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        compiler_fence(Ordering::SeqCst);
        return Err(error);
    }
    Ok(Secret::new(bytes))
}

fn hex_encode(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        encoded.push(HEX[(byte >> 4) as usize] as char);
        encoded.push(HEX[(byte & 0x0f) as usize] as char);
    }
    encoded
}

fn decode_hex(value: &str) -> Option<Vec<u8>> {
    if value.len() % 2 != 0 || !value.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return None;
    }
    let mut decoded = Vec::with_capacity(value.len() / 2);
    for pair in value.as_bytes().chunks_exact(2) {
        let high = hex_nibble(pair[0])?;
        let low = hex_nibble(pair[1])?;
        decoded.push((high << 4) | low);
    }
    Some(decoded)
}

fn hex_nibble(value: u8) -> Option<u8> {
    match value {
        b'0'..=b'9' => Some(value - b'0'),
        b'a'..=b'f' => Some(value - b'a' + 10),
        b'A'..=b'F' => Some(value - b'A' + 10),
        _ => None,
    }
}

fn terminate(child: &mut Child) {
    if matches!(child.try_wait(), Ok(None) | Err(_)) {
        let _ = child.kill();
    }
    let _ = child.wait();
}

fn wait_for_child_exit(child: &mut Child, deadline: Instant) -> bool {
    loop {
        match child.try_wait() {
            Ok(Some(_)) => return true,
            Ok(None) if Instant::now() < deadline => {
                thread::sleep(
                    deadline
                        .saturating_duration_since(Instant::now())
                        .min(Duration::from_millis(50)),
                );
            }
            Ok(None) | Err(_) => return false,
        }
    }
}

fn join_reader_bounded(reader: &mut Option<JoinHandle<()>>, timeout: Duration) -> bool {
    let Some(handle) = reader.take() else {
        return true;
    };
    let deadline = Instant::now() + timeout;
    while !handle.is_finished() && Instant::now() < deadline {
        thread::sleep(Duration::from_millis(10));
    }
    if handle.is_finished() {
        let _ = handle.join();
        true
    } else {
        eprintln!("GLAFIRA Core shutdown: log reader exceeded cleanup bound");
        drop(handle);
        false
    }
}

fn stop_child(
    child: &mut Child,
    stdout_reader: &mut Option<JoinHandle<()>>,
    stderr_reader: &mut Option<JoinHandle<()>>,
) {
    if matches!(child.try_wait(), Ok(None) | Err(_)) {
        let _ = child.kill();
    }
    let _ = child.wait();

    if let Some(reader) = stdout_reader.take() {
        let _ = reader.join();
    }
    if let Some(reader) = stderr_reader.take() {
        let _ = reader.join();
    }
}

fn drain_stderr(mut stderr: impl Read, log_path: PathBuf) {
    let backup_path = log_path.with_file_name("core-lite.stderr.log.1");
    let mut file = match open_bounded_log(&log_path, &backup_path) {
        Ok(file) => file,
        Err(_) => {
            let _ = io::copy(&mut stderr, &mut io::sink());
            return;
        }
    };
    let mut current_size = file.metadata().map(|metadata| metadata.len()).unwrap_or(0);
    let mut buffer = [0_u8; 4096];

    loop {
        let bytes_read = match stderr.read(&mut buffer) {
            Ok(0) | Err(_) => break,
            Ok(count) => count,
        };

        if current_size + bytes_read as u64 > MAX_LOG_BYTES {
            drop(file);
            let _ = fs::remove_file(&backup_path);
            if log_path.exists() {
                let _ = fs::rename(&log_path, &backup_path);
            }
            file = match File::create(&log_path) {
                Ok(file) => file,
                Err(_) => {
                    let _ = io::copy(&mut stderr, &mut io::sink());
                    return;
                }
            };
            current_size = 0;
        }

        if file.write_all(&buffer[..bytes_read]).is_err() {
            let _ = io::copy(&mut stderr, &mut io::sink());
            return;
        }
        current_size += bytes_read as u64;
    }
    let _ = file.flush();
}

fn open_bounded_log(log_path: &Path, backup_path: &Path) -> io::Result<File> {
    let existing_size = fs::metadata(log_path)
        .map(|metadata| metadata.len())
        .unwrap_or(0);
    if existing_size >= MAX_LOG_BYTES {
        let _ = fs::remove_file(backup_path);
        if log_path.exists() {
            fs::rename(log_path, backup_path)?;
        }
        File::create(log_path)
    } else {
        OpenOptions::new().create(true).append(true).open(log_path)
    }
}

fn parse_bound_port(line: &str) -> Result<u16, String> {
    let record = serde_json::from_str::<serde_json::Value>(line)
        .map_err(|_| "Core Lite emitted an invalid startup JSON record".to_string())?;
    if record.get("event").and_then(serde_json::Value::as_str) != Some("mother_core_socket_bound")
        || record.get("host").and_then(serde_json::Value::as_str) != Some(LOOPBACK_HOST)
    {
        return Err("Core Lite did not announce an exact 127.0.0.1 bind".to_string());
    }
    let port = record
        .get("port")
        .and_then(serde_json::Value::as_u64)
        .and_then(|value| u16::try_from(value).ok())
        .filter(|value| *value != 0)
        .ok_or_else(|| "Core Lite announced an invalid port".to_string())?;
    Ok(port)
}

fn bridge_listener_ready(environment: &BridgeEnvironment) -> bool {
    let Ok(host) = environment.host.parse::<std::net::Ipv4Addr>() else {
        return false;
    };
    let Ok(port) = environment.port.parse::<u16>() else {
        return false;
    };
    if port == 0 {
        return false;
    }
    let address = SocketAddr::from((host, port));
    TcpStream::connect_timeout(&address, Duration::from_millis(300)).is_ok()
}

fn health_ready(address: SocketAddr) -> bool {
    health_probe(address, "/health/ready")
}

fn health_bridge_ready(address: SocketAddr) -> bool {
    health_probe(address, "/health/bridge-ready")
}

fn health_probe(address: SocketAddr, path: &str) -> bool {
    const PROBE_TIMEOUT: Duration = Duration::from_millis(1500);
    const MAX_HEADER_BYTES: usize = 4096;
    const MAX_LINE_BYTES: usize = 1024;
    const MAX_BODY_BYTES: usize = 4096;

    let deadline = Instant::now() + PROBE_TIMEOUT;
    let connect_timeout = deadline
        .saturating_duration_since(Instant::now())
        .min(Duration::from_millis(300));
    let Ok(mut stream) = TcpStream::connect_timeout(&address, connect_timeout) else {
        return false;
    };
    let request = format!(
        "GET {path} HTTP/1.1\r\nHost: {}:{}\r\nConnection: close\r\n\r\n",
        LOOPBACK_HOST,
        address.port()
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }

    let mut reader = BufReader::new(stream);
    let Some(status_line) = read_http_line(&mut reader, deadline, MAX_LINE_BYTES, None) else {
        return false;
    };
    if !status_line.starts_with(b"HTTP/1.1 200 ") && !status_line.starts_with(b"HTTP/1.0 200 ") {
        return false;
    }

    let mut header_bytes = status_line.len();
    loop {
        let Some(line) = read_http_line(&mut reader, deadline, MAX_LINE_BYTES, None) else {
            return false;
        };
        header_bytes = header_bytes.saturating_add(line.len());
        if header_bytes > MAX_HEADER_BYTES {
            return false;
        }
        if line.as_slice() == b"\r\n" {
            break;
        }
    }

    let mut body = Vec::new();
    if reader
        .take((MAX_BODY_BYTES + 1) as u64)
        .read_to_end(&mut body)
        .is_err()
    {
        return false;
    }
    body.len() <= MAX_BODY_BYTES
}

fn readiness_payload_is_ready(
    status_line: &str,
    headers: &[(String, String)],
    body: &[u8],
) -> bool {
    let mut status_parts = status_line.split_ascii_whitespace();
    let Some(version) = status_parts.next() else {
        return false;
    };
    let Some(status_code) = status_parts.next() else {
        return false;
    };
    if !matches!(version, "HTTP/1.0" | "HTTP/1.1") || status_code != "200" {
        return false;
    }
    let content_length = headers
        .iter()
        .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
        .and_then(|(_, value)| value.trim().parse::<usize>().ok());
    if content_length != Some(body.len())
        || headers
            .iter()
            .any(|(name, _)| name.eq_ignore_ascii_case("transfer-encoding"))
    {
        return false;
    }
    serde_json::from_slice::<serde_json::Value>(body)
        .ok()
        .and_then(|payload| {
            payload
                .get("status")
                .and_then(serde_json::Value::as_str)
                .map(str::to_owned)
        })
        .as_deref()
        == Some("ready")
}

fn read_http_line(
    reader: &mut BufReader<TcpStream>,
    deadline: Instant,
    max_bytes: usize,
    cancelled: Option<&AtomicBool>,
) -> Option<Vec<u8>> {
    let mut line = Vec::new();
    loop {
        if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
            return None;
        }
        let remaining = deadline.checked_duration_since(Instant::now())?;
        if remaining.is_zero() {
            return None;
        }
        let socket_timeout = if cancelled.is_some() {
            remaining.min(Duration::from_millis(200))
        } else {
            remaining
        };
        reader
            .get_ref()
            .set_read_timeout(Some(socket_timeout))
            .ok()?;
        let mut byte = [0_u8; 1];
        match reader.read_exact(&mut byte) {
            Ok(()) => {}
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
                ) =>
            {
                continue;
            }
            Err(_) => return None,
        }
        line.push(byte[0]);
        if line.len() > max_bytes {
            return None;
        }
        if line.ends_with(b"\r\n") {
            return Some(line);
        }
    }
}

fn read_http_bytes(
    reader: &mut BufReader<TcpStream>,
    deadline: Instant,
    length: usize,
    cancelled: Option<&AtomicBool>,
) -> Option<Vec<u8>> {
    let mut body = Vec::with_capacity(length);
    let mut chunk = [0_u8; 8192];
    while body.len() < length {
        if cancelled.is_some_and(|flag| flag.load(Ordering::Acquire)) {
            zeroize_bytes(&mut body);
            zeroize_bytes(&mut chunk);
            return None;
        }
        // A larger BufReader is used by the unauthenticated readiness probe.
        // It may already hold body bytes after the header terminator. Consume
        // those bytes first; authenticated requests use a one-byte reader so
        // credential-bearing response data is not prefetched into its buffer.
        let buffered_len = reader.buffer().len().min(length - body.len());
        if buffered_len > 0 {
            body.extend_from_slice(&reader.buffer()[..buffered_len]);
            reader.consume(buffered_len);
            continue;
        }
        let remaining = match deadline.checked_duration_since(Instant::now()) {
            Some(remaining) if !remaining.is_zero() => remaining,
            _ => {
                zeroize_bytes(&mut body);
                zeroize_bytes(&mut chunk);
                return None;
            }
        };
        let socket_timeout = if cancelled.is_some() {
            remaining.min(Duration::from_millis(200))
        } else {
            remaining
        };
        if reader
            .get_ref()
            .set_read_timeout(Some(socket_timeout))
            .is_err()
        {
            zeroize_bytes(&mut body);
            zeroize_bytes(&mut chunk);
            return None;
        }
        let read_length = chunk.len().min(length - body.len());
        // Read directly from the socket in bounded chunks after draining the
        // BufReader. This avoids millions of one-byte syscalls for large local
        // model responses while still zeroizing the transient buffer.
        match reader.get_mut().read(&mut chunk[..read_length]) {
            Ok(0) => {
                zeroize_bytes(&mut body);
                zeroize_bytes(&mut chunk);
                return None;
            }
            Ok(read) => {
                body.extend_from_slice(&chunk[..read]);
                zeroize_bytes(&mut chunk[..read]);
            }
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
                ) =>
            {
                continue;
            }
            Err(_) => {
                zeroize_bytes(&mut body);
                zeroize_bytes(&mut chunk);
                return None;
            }
        }
    }
    zeroize_bytes(&mut chunk);
    Some(body)
}

fn zeroize_bytes(bytes: &mut [u8]) {
    for byte in bytes {
        unsafe { std::ptr::write_volatile(byte, 0) };
    }
    compiler_fence(Ordering::SeqCst);
}

fn with_log(message: String, log_path: &Path) -> String {
    let log_bytes = fs::read(log_path).unwrap_or_default();
    let log = String::from_utf8_lossy(&log_bytes);
    let tail = log.lines().rev().take(20).collect::<Vec<_>>();
    if tail.is_empty() {
        message
    } else {
        format!(
            "{message}; Core Lite stderr:\n{}",
            tail.into_iter().rev().collect::<Vec<_>>().join("\n")
        )
    }
}

#[cfg(test)]
mod tests {
    use super::{
        decode_hex, generate_setup_token, health_ready, hex_encode, parse_bound_port,
        read_http_response_with_limits, request_core, request_limits_for_path, wait_for_child_exit,
        BridgeEnvironment, CoreSupervisor, ModelEnvironment, RequestLimits, Secret, LOOPBACK_HOST,
        SHARED_READ_RESPONSE_BODY_LIMIT,
    };
    use hmac::{Hmac, Mac};
    use sha2::Sha256;
    use std::{
        env,
        ffi::OsString,
        fs,
        io::{BufRead, BufReader, Cursor, Read, Write},
        net::{SocketAddr, TcpListener, TcpStream},
        path::Path,
        process::{self, Command, Stdio},
        sync::{atomic::AtomicBool, Arc},
        thread,
        time::{Duration, Instant},
    };

    #[test]
    fn explicit_bridge_environment_rejects_unsafe_restart_settings() {
        let certificate = std::env::temp_dir().join("glafira-bridge-certificate.pem");
        let private_key = std::env::temp_dir().join("glafira-bridge-private-key.pem");
        assert!(
            BridgeEnvironment::from_values("127.0.0.1", 8765, &certificate, &private_key).is_err()
        );
        assert!(
            BridgeEnvironment::from_values("192.0.2.10", 0, &certificate, &private_key).is_err()
        );
        assert!(BridgeEnvironment::from_values(
            "192.0.2.10",
            8765,
            Path::new("relative-certificate.pem"),
            &private_key,
        )
        .is_err());
        assert!(
            BridgeEnvironment::from_values("192.0.2.10", 8765, &certificate, &certificate,)
                .is_err()
        );
        let valid = BridgeEnvironment::from_values("192.0.2.10", 8765, &certificate, &private_key)
            .expect("explicit Bridge TLS settings should be accepted");
        assert_eq!(valid.host, "192.0.2.10");
        assert_eq!(valid.port, "8765");
    }

    #[test]
    fn bridge_listener_readiness_requires_the_configured_socket_to_accept_connections() {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind readiness test listener");
        let port = listener.local_addr().expect("listener address").port();
        let environment = BridgeEnvironment {
            host: "127.0.0.1".to_string(),
            port: port.to_string(),
            tls_cert_file: env::temp_dir()
                .join("bridge-readiness-certificate.pem")
                .to_string_lossy()
                .into_owned(),
            tls_key_file: env::temp_dir()
                .join("bridge-readiness-private-key.pem")
                .to_string_lossy()
                .into_owned(),
        };
        assert!(super::bridge_listener_ready(&environment));
        drop(listener);
        assert!(!super::bridge_listener_ready(&environment));
    }

    #[test]
    fn bridge_environment_is_disabled_when_no_opt_in_values_are_present() {
        let environment =
            BridgeEnvironment::from_lookup(|_| None).expect("unset Bridge environment is valid");
        assert_eq!(environment, None);
    }

    #[test]
    fn persisted_bridge_manifest_restores_endpoint_and_disabled_state() {
        let data_dir = env::temp_dir().join(format!("glafira-bridge-manifest-{}", process::id()));
        let _ = fs::remove_dir_all(&data_dir);
        let generation = "a".repeat(32);
        let generation_dir = data_dir.join("bridge-tls").join(&generation);
        fs::create_dir_all(&generation_dir).expect("create Bridge generation");
        fs::write(generation_dir.join("certificate.pem"), b"certificate")
            .expect("write certificate");
        fs::write(generation_dir.join("private-key.pem"), b"private-key")
            .expect("write private key");
        fs::write(
            data_dir.join("bridge-tls").join("active.json"),
            serde_json::json!({
                "generation": generation,
                "bind_host": "192.0.2.10",
                "bind_port": 8765
            })
            .to_string(),
        )
        .expect("write active manifest");

        let restored = BridgeEnvironment::from_manifest(&data_dir)
            .expect("valid manifest")
            .expect("manifest exists")
            .expect("Bridge is enabled");
        assert_eq!(restored.host(), "192.0.2.10");
        assert_eq!(restored.port(), "8765");

        fs::write(
            data_dir.join("bridge-tls").join("active.json"),
            r#"{"generation":null,"bind_host":null,"bind_port":null}"#,
        )
        .expect("write disabled manifest");
        assert!(BridgeEnvironment::from_manifest(&data_dir)
            .expect("disabled manifest")
            .is_some_and(|environment| environment.is_none()));

        fs::remove_dir_all(&data_dir).expect("remove Bridge manifest test data");
    }

    #[test]
    fn persisted_manifest_keeps_local_core_startup_recoverable_when_material_is_missing() {
        let data_dir = env::temp_dir().join(format!("glafira-bridge-missing-{}", process::id()));
        let root = data_dir.join("bridge-tls");
        let _ = fs::remove_dir_all(&data_dir);
        fs::create_dir_all(&root).expect("create Bridge TLS directory");
        let generation = "b".repeat(32);
        fs::write(
            root.join("active.json"),
            serde_json::json!({
                "generation": generation,
                "bind_host": "192.0.2.10",
                "bind_port": 8765
            })
            .to_string(),
        )
        .expect("write active manifest");

        let restored = BridgeEnvironment::from_manifest(&data_dir)
            .expect("manifest can be read")
            .expect("manifest exists")
            .expect("Bridge configuration remains recoverable");
        assert_eq!(restored.generation().as_deref(), Some(generation.as_str()));

        fs::remove_dir_all(&data_dir).expect("remove missing-material test data");
    }

    #[test]
    fn persisted_bridge_manifest_rejects_legacy_or_incomplete_schema() {
        let data_dir = env::temp_dir().join(format!("glafira-bridge-legacy-{}", process::id()));
        let root = data_dir.join("bridge-tls");
        let _ = fs::remove_dir_all(&data_dir);
        fs::create_dir_all(&root).expect("create Bridge TLS directory");
        fs::write(root.join("active.json"), r#"{"generation":null}"#)
            .expect("write legacy manifest");
        assert!(BridgeEnvironment::from_manifest(&data_dir).is_err());
        fs::remove_dir_all(&data_dir).expect("remove legacy manifest test data");
    }

    #[test]
    fn rejected_persisted_bridge_manifest_disables_bridge_without_environment_fallback() {
        use std::cell::Cell;

        let data_dir =
            env::temp_dir().join(format!("glafira-bridge-invalid-start-{}", process::id()));
        let root = data_dir.join("bridge-tls");
        let _ = fs::remove_dir_all(&data_dir);
        fs::create_dir_all(&root).expect("create Bridge TLS directory");
        fs::write(root.join("active.json"), "{not-json")
            .expect("write malformed persisted manifest");

        let lookup_calls = Cell::new(0usize);
        let result = super::bridge_environment_for_start(&data_dir, |_| {
            lookup_calls.set(lookup_calls.get() + 1);
            Some(OsString::from("must-not-be-used"))
        })
        .expect("invalid optional Bridge configuration must not abort Core startup");

        assert!(
            result.is_none(),
            "rejected manifest must leave Bridge disabled"
        );
        assert_eq!(lookup_calls.get(), 0, "environment fallback must not run");

        fs::remove_dir_all(&data_dir).expect("remove invalid manifest test data");
    }

    #[test]
    fn absent_persisted_manifest_keeps_environment_opt_in_behavior() {
        use std::cell::Cell;

        let data_dir =
            env::temp_dir().join(format!("glafira-bridge-absent-start-{}", process::id()));
        let _ = fs::remove_dir_all(&data_dir);
        let lookup_calls = Cell::new(0usize);
        let result = super::bridge_environment_for_start(&data_dir, |_| {
            lookup_calls.set(lookup_calls.get() + 1);
            None
        })
        .expect("absent optional manifest should permit environment lookup");
        assert!(result.is_none());
        assert_eq!(
            lookup_calls.get(),
            4,
            "all four opt-in values should be checked"
        );
        let _ = fs::remove_dir_all(&data_dir);
    }

    #[test]
    fn invalid_persisted_bridge_manifest_schema_disables_bridge_without_environment_fallback() {
        use std::cell::Cell;

        let data_dir =
            env::temp_dir().join(format!("glafira-bridge-invalid-schema-{}", process::id()));
        let root = data_dir.join("bridge-tls");
        let _ = fs::remove_dir_all(&data_dir);
        fs::create_dir_all(&root).expect("create Bridge TLS directory");
        fs::write(root.join("active.json"), r#"{"generation":null}"#)
            .expect("write invalid persisted manifest schema");

        let lookup_calls = Cell::new(0usize);
        let result = super::bridge_environment_for_start(&data_dir, |_| {
            lookup_calls.set(lookup_calls.get() + 1);
            Some(OsString::from("must-not-be-used"))
        })
        .expect("invalid optional Bridge schema must not abort Core startup");

        assert!(result.is_none());
        assert_eq!(lookup_calls.get(), 0, "environment fallback must not run");
        fs::remove_dir_all(&data_dir).expect("remove invalid schema test data");
    }

    #[cfg(unix)]
    #[test]
    fn untrusted_bridge_storage_symlink_disables_bridge_without_environment_fallback() {
        use std::cell::Cell;
        use std::os::unix::fs::symlink;

        let data_dir =
            env::temp_dir().join(format!("glafira-bridge-untrusted-root-{}", process::id()));
        let outside =
            env::temp_dir().join(format!("glafira-bridge-untrusted-target-{}", process::id()));
        let _ = fs::remove_dir_all(&data_dir);
        let _ = fs::remove_dir_all(&outside);
        fs::create_dir_all(&data_dir).expect("create Core data directory");
        fs::create_dir_all(&outside).expect("create external target directory");
        symlink(&outside, data_dir.join("bridge-tls")).expect("create untrusted Bridge symlink");

        let lookup_calls = Cell::new(0usize);
        let result = super::bridge_environment_for_start(&data_dir, |_| {
            lookup_calls.set(lookup_calls.get() + 1);
            Some(OsString::from("must-not-be-used"))
        })
        .expect("untrusted optional Bridge path must not abort Core startup");

        assert!(result.is_none());
        assert_eq!(lookup_calls.get(), 0, "environment fallback must not run");
        fs::remove_dir_all(&data_dir).expect("remove symlink test data");
        fs::remove_dir_all(&outside).expect("remove symlink target data");
    }

    #[test]
    fn partial_bridge_environment_is_disabled_without_failing_core_startup() {
        let environment = [("GLAFIRA_BRIDGE_HOST", OsString::from("192.0.2.10"))];
        let result = BridgeEnvironment::from_lookup(|name| {
            environment
                .iter()
                .find(|(key, _)| *key == name)
                .map(|(_, value)| value.clone())
        });
        assert!(result
            .expect("partial Bridge configuration is non-fatal")
            .is_none());
    }

    #[test]
    fn empty_bridge_environment_values_disable_bridge_without_failing_core_startup() {
        let environment = [
            ("GLAFIRA_BRIDGE_HOST", OsString::from("192.0.2.10")),
            ("GLAFIRA_BRIDGE_PORT", OsString::from("8765")),
            ("GLAFIRA_BRIDGE_TLS_CERT_FILE", OsString::from("")),
            (
                "GLAFIRA_BRIDGE_TLS_KEY_FILE",
                OsString::from("C:\\keys\\bridge.key"),
            ),
        ];
        let result = BridgeEnvironment::from_lookup(|name| {
            environment
                .iter()
                .find(|(key, _)| *key == name)
                .map(|(_, value)| value.clone())
        });
        assert!(result.expect("empty Bridge values are non-fatal").is_none());
    }

    #[test]
    fn bridge_environment_forwards_only_the_explicit_allowlist() {
        use std::collections::HashMap;

        let environment = [
            ("GLAFIRA_BRIDGE_HOST", OsString::from("192.0.2.10")),
            ("GLAFIRA_BRIDGE_PORT", OsString::from("8765")),
            (
                "GLAFIRA_BRIDGE_TLS_CERT_FILE",
                OsString::from("C:\\keys\\bridge.crt"),
            ),
            (
                "GLAFIRA_BRIDGE_TLS_KEY_FILE",
                OsString::from("C:\\keys\\bridge.key"),
            ),
            (
                "UNRELATED_PARENT_SECRET",
                OsString::from("must-not-be-forwarded"),
            ),
        ]
        .into_iter()
        .collect::<HashMap<_, _>>();
        let bridge = BridgeEnvironment::from_lookup(|name| environment.get(name).cloned())
            .expect("complete Bridge configuration")
            .expect("Bridge opt-in should be enabled");

        let mut command = Command::new("core-lite-test");
        command.env_clear();
        bridge.apply_to(&mut command);

        let forwarded = command
            .get_envs()
            .map(|(name, value)| {
                (
                    name.to_string_lossy().into_owned(),
                    value.map(|value| value.to_string_lossy().into_owned()),
                )
            })
            .collect::<HashMap<_, _>>();
        assert_eq!(forwarded.len(), 4);
        assert_eq!(
            forwarded.get("GLAFIRA_BRIDGE_HOST"),
            Some(&Some("192.0.2.10".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_BRIDGE_PORT"),
            Some(&Some("8765".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_BRIDGE_TLS_CERT_FILE"),
            Some(&Some("C:\\keys\\bridge.crt".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_BRIDGE_TLS_KEY_FILE"),
            Some(&Some("C:\\keys\\bridge.key".to_string()))
        );
        assert!(!forwarded.contains_key("UNRELATED_PARENT_SECRET"));
    }

    #[test]
    fn local_model_environment_is_disabled_when_not_explicitly_configured() {
        let environment =
            ModelEnvironment::from_lookup(|_| None).expect("unset model configuration is valid");
        assert_eq!(environment, None);
    }

    #[test]
    fn local_model_environment_rejects_non_loopback_and_invalid_values() {
        for url in [
            "http://localhost:8080",
            "http://192.168.1.10:8080",
            "https://127.0.0.1:8080",
            "http://127.0.0.1:0",
            "http://127.0.0.1:8080/admin",
        ] {
            let result = ModelEnvironment::from_lookup(|name| match name {
                "GLAFIRA_LLAMA_CPP_URL" => Some(OsString::from(url)),
                _ => None,
            });
            assert!(result.is_err(), "unexpectedly accepted {url}");
        }
    }

    #[test]
    fn local_model_environment_forwards_only_the_explicit_allowlist() {
        use std::collections::HashMap;

        let environment = [
            (
                "GLAFIRA_LLAMA_CPP_URL",
                OsString::from("http://127.0.0.1:8080/v1"),
            ),
            (
                "GLAFIRA_LLAMA_CPP_MODEL",
                OsString::from("Qwen2.5-14B-Instruct"),
            ),
            ("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS", OsString::from("90")),
            (
                "UNRELATED_PARENT_SECRET",
                OsString::from("must-not-be-forwarded"),
            ),
        ]
        .into_iter()
        .collect::<HashMap<_, _>>();
        let model = ModelEnvironment::from_lookup(|name| environment.get(name).cloned())
            .expect("valid local model configuration")
            .expect("explicit local model opt-in");

        let mut command = Command::new("core-lite-test");
        command.env_clear();
        model.apply_to(&mut command);
        let forwarded = command
            .get_envs()
            .map(|(name, value)| {
                (
                    name.to_string_lossy().into_owned(),
                    value.map(|value| value.to_string_lossy().into_owned()),
                )
            })
            .collect::<HashMap<_, _>>();
        assert_eq!(forwarded.len(), 3);
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_URL"),
            Some(&Some("http://127.0.0.1:8080".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_MODEL"),
            Some(&Some("Qwen2.5-14B-Instruct".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS"),
            Some(&Some("90".to_string()))
        );
        assert!(!forwarded.contains_key("UNRELATED_PARENT_SECRET"));
    }

    #[test]
    fn persisted_model_settings_build_only_a_fixed_loopback_environment() {
        use std::collections::HashMap;

        let disabled = ModelEnvironment::from_settings(false, 8080, "local-model", 120)
            .expect("valid disabled settings");
        assert!(disabled.is_none());

        let enabled = ModelEnvironment::from_settings(true, 8080, "qwen2.5-1.5b", 90)
            .expect("valid enabled settings")
            .expect("enabled settings produce an adapter environment");
        let mut command = Command::new("core-lite-test");
        command.env_clear();
        enabled.apply_to(&mut command);
        let forwarded = command
            .get_envs()
            .map(|(name, value)| {
                (
                    name.to_string_lossy().into_owned(),
                    value.map(|value| value.to_string_lossy().into_owned()),
                )
            })
            .collect::<HashMap<_, _>>();
        assert_eq!(forwarded.len(), 3);
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_URL"),
            Some(&Some("http://127.0.0.1:8080".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_MODEL"),
            Some(&Some("qwen2.5-1.5b".to_string()))
        );
        assert_eq!(
            forwarded.get("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS"),
            Some(&Some("90".to_string()))
        );

        assert!(ModelEnvironment::from_settings(true, 0, "qwen2.5-1.5b", 90).is_err());
        assert!(ModelEnvironment::from_settings(true, 8080, "bad model", 90).is_err());
        assert!(ModelEnvironment::from_settings(true, 8080, "qwen2.5-1.5b", 601).is_err());
    }

    #[test]
    fn password_authenticated_session_recovery_uses_extended_response_timeout() {
        assert_eq!(
            super::response_timeout_for("/auth/sessions/recover"),
            Duration::from_secs(40)
        );
        assert_eq!(
            super::response_timeout_for("/auth/session"),
            Duration::from_secs(4)
        );
    }

    fn read_test_request(reader: &mut BufReader<TcpStream>) -> String {
        reader
            .get_ref()
            .set_read_timeout(Some(Duration::from_secs(3)))
            .expect("set bounded test read timeout");
        let mut request_line = String::new();
        let bytes = reader
            .read_line(&mut request_line)
            .expect("read request line");
        assert_ne!(bytes, 0, "client closed before sending a request line");
        let mut request_text = request_line.clone();
        let mut content_length = 0_usize;
        loop {
            let mut header = String::new();
            let bytes = reader.read_line(&mut header).expect("read request header");
            assert_ne!(bytes, 0, "client closed before completing request headers");
            request_text.push_str(&header);
            if header == "\r\n" {
                break;
            }
            if let Some((name, value)) = header.split_once(':') {
                if name.eq_ignore_ascii_case("content-length") {
                    content_length = value.trim().parse().expect("content length");
                }
            }
        }
        if content_length > 0 {
            let mut body = vec![0_u8; content_length];
            reader.read_exact(&mut body).expect("read request body");
        }
        request_text
    }

    fn write_test_response(
        stream: &mut TcpStream,
        status: &str,
        body: &[u8],
        close_connection: bool,
    ) {
        let connection = if close_connection {
            "close"
        } else {
            "keep-alive"
        };
        write!(
            stream,
            "HTTP/1.1 {status}\r\nContent-Length: {}\r\nConnection: {connection}\r\n\r\n",
            body.len()
        )
        .expect("write response headers");
        stream.write_all(body).expect("write response body");
    }

    fn challenge_proof(secret: &[u8], request_text: &str) -> String {
        let request_line = request_text.lines().next().expect("challenge request line");
        let path = request_line
            .split_ascii_whitespace()
            .nth(1)
            .expect("challenge path");
        let nonce_hex = path.split("nonce=").nth(1).expect("nonce query");
        let nonce = decode_hex(nonce_hex).expect("valid nonce hex");
        let mut mac = Hmac::<Sha256>::new_from_slice(secret).expect("HMAC key");
        mac.update(&nonce);
        hex_encode(&mac.finalize().into_bytes())
    }

    fn spawn_long_running_child() -> process::Child {
        #[cfg(windows)]
        {
            Command::new("powershell.exe")
                .args([
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Start-Sleep -Seconds 30",
                ])
                .spawn()
                .expect("spawn long-running Windows child")
        }
        #[cfg(not(windows))]
        {
            Command::new("sleep")
                .arg("30")
                .spawn()
                .expect("spawn long-running child")
        }
    }

    #[test]
    #[test]
    fn child_exit_wait_is_bounded_and_detects_a_crashed_child() {
        #[cfg(windows)]
        let mut exited = Command::new("cmd.exe")
            .args(["/C", "exit 0"])
            .spawn()
            .expect("spawn exited child");
        #[cfg(not(windows))]
        let mut exited = Command::new("sh")
            .args(["-c", "exit 0"])
            .spawn()
            .expect("spawn exited child");
        assert!(wait_for_child_exit(
            &mut exited,
            Instant::now() + Duration::from_secs(5)
        ));

        let mut live = spawn_long_running_child();
        let deadline = Instant::now() + Duration::from_millis(30);
        assert!(!wait_for_child_exit(&mut live, deadline));
        live.kill().expect("force-stop bounded-wait child");
        assert!(wait_for_child_exit(
            &mut live,
            Instant::now() + Duration::from_secs(5)
        ));
    }

    #[cfg(windows)]
    #[test]
    fn windows_process_job_terminates_the_supervised_child() {
        let mut child = spawn_long_running_child();
        let job = super::WindowsProcessJob::assign(&child)
            .expect("assign supervised child to Windows job object");
        job.terminate().expect("terminate Windows process job");
        assert!(wait_for_child_exit(
            &mut child,
            Instant::now() + Duration::from_secs(5)
        ));
    }

    fn supervised_shutdown_uses_same_connection_hmac_and_exact_child_guard() {
        const BRIDGE_SECRET: &[u8] =
            b"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind shutdown listener");
        let address = listener.local_addr().expect("shutdown listener address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept shutdown request");
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .expect("set shutdown read timeout");
            let mut reader = BufReader::new(stream.try_clone().expect("clone shutdown stream"));
            let challenge_line = read_test_request(&mut reader);
            assert!(challenge_line.contains("/internal/bridge/shutdown/challenge?nonce="));
            let nonce_hex = challenge_line
                .lines()
                .next()
                .and_then(|line| line.split("nonce=").nth(1))
                .and_then(|value| value.split_ascii_whitespace().next())
                .expect("shutdown challenge nonce");
            let nonce = super::decode_hex(nonce_hex).expect("decode shutdown challenge nonce");
            let mut challenge_mac =
                Hmac::<Sha256>::new_from_slice(BRIDGE_SECRET).expect("shutdown challenge HMAC key");
            challenge_mac.update(b"GET\n/internal/bridge/shutdown/challenge\n");
            challenge_mac.update(&nonce);
            let expected_challenge_request = format!(
                "X-GLAFIRA-Bridge-Shutdown-Request: {}\r\n",
                hex_encode(&challenge_mac.finalize().into_bytes())
            );
            assert!(challenge_line.contains(&expected_challenge_request));
            let challenge = format!(
                r#"{{"proof":"{}"}}"#,
                challenge_proof(BRIDGE_SECRET, &challenge_line)
            );
            write_test_response(&mut stream, "200 OK", challenge.as_bytes(), false);

            let shutdown_request = read_test_request(&mut reader);
            assert!(shutdown_request.starts_with("POST /internal/bridge/shutdown HTTP/1.1"));
            assert!(shutdown_request.contains("Content-Length: 0\r\n"));
            let nonce_hex = challenge_line
                .lines()
                .next()
                .and_then(|line| line.split("nonce=").nth(1))
                .and_then(|value| value.split_ascii_whitespace().next())
                .expect("shutdown nonce");
            let nonce = super::decode_hex(nonce_hex).expect("decode shutdown nonce");
            let mut mac = Hmac::<Sha256>::new_from_slice(BRIDGE_SECRET).expect("HMAC key");
            mac.update(b"POST\n/internal/bridge/shutdown\n");
            mac.update(&nonce);
            let expected = format!(
                "X-GLAFIRA-Bridge-Shutdown-Proof: {}\r\n",
                hex_encode(&mac.finalize().into_bytes())
            );
            assert!(shutdown_request.contains(&expected));
            assert!(shutdown_request
                .contains(&format!("X-GLAFIRA-Bridge-Shutdown-Nonce: {nonce_hex}\r\n")));
            assert!(!shutdown_request.contains("Authorization:"));
            assert!(!shutdown_request.contains("X-GLAFIRA-Setup-Token:"));
            write_test_response(
                &mut stream,
                "202 Accepted",
                br#"{"status":"shutting_down"}"#,
                true,
            );
        });

        let mut child = spawn_long_running_child();
        let response = super::request_core_inner(
            address,
            Some(&mut child),
            BRIDGE_SECRET,
            "POST",
            super::SHUTDOWN_PATH,
            None,
            None,
            None,
            None,
            super::RequestLimits::shutdown(),
            None,
        )
        .expect("authenticated shutdown request");
        assert_eq!(response.status, 202);
        child.kill().expect("stop test child");
        let _ = child.wait();
        server.join().expect("shutdown server thread");
    }

    #[test]
    fn public_local_http_client_cannot_request_supervised_shutdown() {
        let listener =
            TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind rejected shutdown listener");
        listener
            .set_nonblocking(true)
            .expect("make shutdown listener nonblocking");
        let address = listener.local_addr().expect("rejected shutdown address");
        let error = request_core(
            address,
            b"b".repeat(64).as_slice(),
            "POST",
            super::SHUTDOWN_PATH,
            None,
            None,
            None,
            None,
        )
        .err()
        .expect("shutdown requires the supervised child handle");
        assert_eq!(error, "invalid supervised Core shutdown request");
        assert!(
            matches!(listener.accept(), Err(error) if error.kind() == std::io::ErrorKind::WouldBlock),
            "unprivileged local request must not reach the listener"
        );
    }

    #[test]
    fn shutdown_rejects_a_listener_that_cannot_prove_the_supervised_secret() {
        const BRIDGE_SECRET: &[u8] =
            b"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind fake shutdown listener");
        let address = listener.local_addr().expect("fake shutdown address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept shutdown challenge");
            let mut reader = BufReader::new(stream.try_clone().expect("clone fake stream"));
            let challenge = read_test_request(&mut reader);
            assert!(challenge.contains("/internal/bridge/shutdown/challenge?nonce="));
            let invalid = format!(r#"{{"proof":"{}"}}"#, "00".repeat(32));
            write_test_response(&mut stream, "200 OK", invalid.as_bytes(), false);
            let mut next = [0_u8; 1];
            assert_eq!(
                reader.read(&mut next).unwrap_or(0),
                0,
                "untrusted listener must not receive shutdown credentials"
            );
        });

        let mut child = spawn_long_running_child();
        let result = super::request_core_inner(
            address,
            Some(&mut child),
            BRIDGE_SECRET,
            "POST",
            super::SHUTDOWN_PATH,
            None,
            None,
            None,
            None,
            super::RequestLimits::shutdown(),
            None,
        );
        assert!(result.is_err());
        child.kill().expect("stop test child");
        let _ = child.wait();
        server.join().expect("fake shutdown server thread");
    }

    #[test]
    fn readiness_probe_reads_body_buffered_with_response_headers() {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind readiness listener");
        let address = listener.local_addr().expect("read readiness address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept readiness probe");
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .expect("set readiness request timeout");
            let mut reader = BufReader::new(stream.try_clone().expect("clone readiness stream"));
            let _request = read_test_request(&mut reader);
            let body = b"{\"status\":\"ready\"}";
            let mut response = format!(
                "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            )
            .into_bytes();
            response.extend_from_slice(body);
            stream
                .write_all(&response)
                .expect("write combined readiness response");
        });
        assert!(health_ready(address));
        server.join().expect("readiness server thread");
    }

    #[test]
    fn local_core_http_client_rejects_non_loopback_addresses_before_connecting() {
        let address = SocketAddr::from(([192, 0, 2, 1], 43123));
        match request_core(
            address,
            b"b".repeat(64).as_slice(),
            "GET",
            "/auth/setup/status",
            None,
            None,
            None,
            None,
        ) {
            Err(error) => assert_eq!(error, "invalid local Core request"),
            Ok(_) => panic!("non-loopback Core request must be rejected before connect"),
        }
    }

    #[test]
    fn exited_supervised_child_never_connects_to_a_replacement_listener() {
        #[cfg(windows)]
        let mut child = Command::new("powershell.exe")
            .args(["-NoProfile", "-Command", "Start-Sleep -Seconds 30"])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn temporary child");
        #[cfg(not(windows))]
        let mut child = Command::new("sleep")
            .arg("30")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn temporary child");
        child.kill().expect("stop temporary child");
        let _ = child.wait();

        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind replacement listener");
        listener
            .set_nonblocking(true)
            .expect("set nonblocking listener");
        let address = listener.local_addr().expect("replacement listener address");
        let result = super::request_core_inner(
            address,
            Some(&mut child),
            b"b".repeat(64).as_slice(),
            "POST",
            "/auth/login",
            None,
            None,
            Some(b"{\"password\":\"never-send-this\"}"),
            None,
            super::RequestLimits::standard("/auth/login"),
            None,
        );
        assert!(matches!(result, Err(error) if error == "Core Lite process is no longer running"));
        assert!(
            matches!(listener.accept(), Err(error) if error.kind() == std::io::ErrorKind::WouldBlock),
            "no connection should be made to a replacement listener"
        );
    }

    #[test]
    fn setup_tokens_are_unique_hex_and_secret_clear_zeroizes_memory() {
        let first = generate_setup_token().expect("OS CSPRNG should be available");
        let second = generate_setup_token().expect("OS CSPRNG should be available");
        assert_eq!(first.as_bytes().len(), 64);
        assert!(first.as_bytes().iter().all(u8::is_ascii_hexdigit));
        assert_ne!(first.as_bytes(), second.as_bytes());

        let mut secret = Secret::new(b"short-lived-secret".to_vec());
        secret.clear();
        assert!(secret.as_bytes().iter().all(|byte| *byte == 0));
    }

    #[test]
    fn local_core_http_client_sends_credentials_only_after_same_connection_proof() {
        const BRIDGE_SECRET: &[u8] =
            b"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind local test listener");
        let address = listener.local_addr().expect("local address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept local request");
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .expect("set test read timeout");
            let mut reader = BufReader::new(stream.try_clone().expect("clone test stream"));
            let challenge_line = read_test_request(&mut reader);
            assert!(challenge_line.contains("/internal/bridge/challenge?nonce="));
            let proof = challenge_proof(BRIDGE_SECRET, &challenge_line);
            let challenge_body = format!(r#"{{"proof":"{proof}"}}"#);
            write_test_response(&mut stream, "200 OK", challenge_body.as_bytes(), false);

            let owner_request = read_test_request(&mut reader);
            assert!(owner_request.starts_with("GET /auth/setup/status "));
            // The setup credential is sent only after the HMAC proof was accepted.
            assert!(owner_request.contains("X-GLAFIRA-Setup-Token: abcdef012345\r\n"));
            let body = br#"{"owner_initialized":false}"#;
            write_test_response(&mut stream, "200 OK", body, true);
        });

        let response = request_core(
            address,
            BRIDGE_SECRET,
            "GET",
            "/auth/setup/status",
            Some(b"abcdef012345"),
            None,
            None,
            None,
        )
        .expect("authenticated local Core request");
        assert_eq!(response.status, 200);
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&response.body).expect("JSON response")
                ["owner_initialized"],
            false
        );
        server.join().expect("test server");
    }

    #[test]
    fn fake_loopback_listener_receives_no_credentials_without_valid_core_proof() {
        const BRIDGE_SECRET: &[u8] =
            b"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind fake listener");
        let address = listener.local_addr().expect("local address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept challenge");
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .expect("set test read timeout");
            let mut reader = BufReader::new(stream.try_clone().expect("clone fake stream"));
            let challenge_line = read_test_request(&mut reader);
            assert!(challenge_line.contains("/internal/bridge/challenge?nonce="));
            let wrong_proof = format!(r#"{{"proof":"{}"}}"#, "00".repeat(32));
            write_test_response(&mut stream, "200 OK", wrong_proof.as_bytes(), false);

            // The client must close without writing the password/setup header or
            // issuing the credential-bearing request on an untrusted listener.
            let mut next = [0_u8; 1];
            let received = reader.read(&mut next).unwrap_or(0);
            assert_eq!(received, 0, "fake listener received a second request");
        });

        let result = request_core(
            address,
            BRIDGE_SECRET,
            "POST",
            "/auth/setup",
            Some(b"setup-token-must-not-leak"),
            None,
            Some(br#"{"password":"a sufficiently long owner password"}"#),
            None,
        );
        assert!(result.is_err());
        server.join().expect("fake listener test");
    }

    #[test]
    fn local_core_http_client_rejects_chunked_and_complete_oversized_responses() {
        const BRIDGE_SECRET: &[u8] =
            b"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        for oversized in [false, true] {
            let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind local test listener");
            let address = listener.local_addr().expect("local address");
            let server = thread::spawn(move || {
                let (mut stream, _) = listener.accept().expect("accept local request");
                let mut reader = BufReader::new(stream.try_clone().expect("clone test stream"));
                let challenge_line = read_test_request(&mut reader);
                let proof = challenge_proof(BRIDGE_SECRET, &challenge_line);
                let challenge_body = format!(r#"{{"proof":"{proof}"}}"#);
                write_test_response(&mut stream, "200 OK", challenge_body.as_bytes(), false);
                let _actual_request = read_test_request(&mut reader);
                if oversized {
                    let body = vec![b'x'; 20000];
                    write_test_response(&mut stream, "200 OK", &body, true);
                } else {
                    stream
                        .write_all(
                            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n0\r\n\r\n",
                        )
                        .expect("write chunked response");
                }
            });
            assert!(request_core(
                address,
                BRIDGE_SECRET,
                "GET",
                "/auth/setup/status",
                None,
                None,
                None,
                None,
            )
            .is_err());
            server.join().expect("test server");
        }
    }

    #[test]
    fn accepts_python_default_json_whitespace_in_startup_record() {
        assert_eq!(
            parse_bound_port(
                r#"{"event": "mother_core_socket_bound", "host": "127.0.0.1", "port": 43123}"#
            ),
            Ok(43123)
        );
    }

    #[test]
    fn rejects_non_loopback_or_invalid_startup_records() {
        assert!(parse_bound_port(
            r#"{"event":"mother_core_socket_bound","host":"0.0.0.0","port":43123}"#
        )
        .is_err());
        assert!(
            parse_bound_port(r#"{"event":"unexpected","host":"127.0.0.1","port":43123}"#).is_err()
        );
        assert!(parse_bound_port(
            r#"{"event":"mother_core_socket_bound","host":"127.0.0.1","port":0}"#
        )
        .is_err());
        assert!(parse_bound_port(
            r#"{"event":"mother_core_socket_bound","host":"127.0.0.1 ","port":43123}"#
        )
        .is_err());
        assert!(parse_bound_port(
            r#"{"event":"mother_core_socket_bound","host":"127.0.0.1","port":"43123"}"#
        )
        .is_err());
    }

    #[test]
    fn readiness_requires_exact_http_success_and_complete_ready_payload() {
        assert!(super::readiness_payload_is_ready(
            "HTTP/1.1 200 OK",
            &[("content-length".to_string(), "18".to_string())],
            br#"{"status":"ready"}"#
        ));
        assert!(!super::readiness_payload_is_ready(
            "HTTP/1.1 200 OK",
            &[],
            br#"{"status":"ready"}"#
        ));
        assert!(!super::readiness_payload_is_ready(
            "HTTP/1.1 2000 OK",
            &[("content-length".to_string(), "18".to_string())],
            br#"{"status":"ready"}"#
        ));
        assert!(super::readiness_payload_is_ready(
            "HTTP/1.1 200",
            &[("content-length".to_string(), "18".to_string())],
            br#"{"status":"ready"}"#
        ));
        assert!(super::readiness_payload_is_ready(
            "HTTP/1.1 200 Multi Word Reason Phrase",
            &[("content-length".to_string(), "18".to_string())],
            br#"{"status":"ready"}"#
        ));
        assert!(!super::readiness_payload_is_ready(
            "HTTP/1.1 200 OK",
            &[("content-length".to_string(), "0".to_string())],
            b""
        ));
    }

    #[test]
    fn stderr_diagnostics_survive_invalid_utf8_bytes() {
        let directory =
            env::temp_dir().join(format!("glafira-core-invalid-utf8-{}", process::id()));
        let _ = fs::remove_dir_all(&directory);
        fs::create_dir_all(&directory).expect("create test log directory");
        let log_path = directory.join("core-lite.stderr.log");
        fs::write(&log_path, b"readable diagnostic\ninvalid: \xff\n")
            .expect("write mixed UTF-8 log");
        let diagnostic = super::with_log("startup failed".to_string(), &log_path);
        assert!(diagnostic.contains("readable diagnostic"));
        assert!(diagnostic.contains("invalid:"));
        assert!(diagnostic.contains('\u{fffd}'));
        let _ = fs::remove_dir_all(&directory);
    }

    #[test]
    fn stderr_log_rotation_keeps_both_files_bounded() {
        let directory =
            env::temp_dir().join(format!("glafira-core-log-rotation-{}", process::id()));
        let _ = fs::remove_dir_all(&directory);
        fs::create_dir_all(&directory).expect("create test log directory");
        let log_path = directory.join("core-lite.stderr.log");
        let payload = vec![b'x'; super::MAX_LOG_BYTES as usize + 8192];

        super::drain_stderr(Cursor::new(payload), log_path.clone());

        let active_size = fs::metadata(&log_path).expect("active log exists").len();
        let backup_size = fs::metadata(directory.join("core-lite.stderr.log.1"))
            .expect("rotated log exists")
            .len();
        assert!(active_size <= super::MAX_LOG_BYTES);
        assert!(backup_size <= super::MAX_LOG_BYTES);
        let _ = fs::remove_dir_all(&directory);
    }

    #[test]
    fn cancelled_startup_does_not_spawn_a_process() {
        let cancellation = Arc::new(AtomicBool::new(true));
        let data_dir =
            env::temp_dir().join(format!("glafira-core-cancelled-start-{}", process::id()));
        let result =
            CoreSupervisor::start(Path::new("missing-core-lite.exe"), &data_dir, cancellation);
        assert!(matches!(result, Err(error) if error.contains("cancelled")));
        assert!(!data_dir.exists());
    }

    #[test]
    fn packaged_core_process_starts_and_stops_when_artifact_is_provided() {
        let Ok(executable) = env::var("GLAFIRA_CORE_TEST_EXECUTABLE") else {
            return;
        };
        let data_dir =
            env::temp_dir().join(format!("glafira-core-supervisor-test-{}", process::id()));
        let _ = fs::remove_dir_all(&data_dir);

        let cancellation = Arc::new(AtomicBool::new(false));
        let mut supervisor =
            CoreSupervisor::start(Path::new(&executable), &data_dir, Arc::clone(&cancellation))
                .expect("packaged Core Lite should announce its loopback bind");
        let readiness_deadline = std::time::Instant::now() + std::time::Duration::from_secs(15);
        while !supervisor.is_ready() && std::time::Instant::now() < readiness_deadline {
            std::thread::sleep(std::time::Duration::from_millis(100));
        }
        assert!(
            supervisor.is_ready(),
            "packaged Core Lite should become ready"
        );
        assert!(supervisor.endpoint().starts_with("http://127.0.0.1:"));

        supervisor
            .restart()
            .expect("supervisor should restart the same Core Lite executable");
        let restart_deadline = std::time::Instant::now() + std::time::Duration::from_secs(15);
        while !supervisor.is_ready() && std::time::Instant::now() < restart_deadline {
            std::thread::sleep(std::time::Duration::from_millis(100));
        }
        assert!(
            supervisor.is_ready(),
            "restarted Core Lite should pass its readiness probe"
        );

        let missing_certificate = std::env::temp_dir().join(format!(
            "glafira-missing-bridge-certificate-{}.pem",
            process::id()
        ));
        let missing_private_key = std::env::temp_dir().join(format!(
            "glafira-missing-bridge-private-key-{}.pem",
            process::id()
        ));
        let invalid_bridge = BridgeEnvironment::from_values(
            "192.0.2.10",
            8765,
            &missing_certificate,
            &missing_private_key,
        )
        .expect("absolute Bridge TLS paths should pass desktop input validation");
        assert!(supervisor
            .restart_with_bridge_environment(Some(invalid_bridge))
            .is_err());
        assert!(
            supervisor.is_ready(),
            "failed replacement must restore the previous ready Core Lite process"
        );
        assert!(
            supervisor.bridge_environment.is_none(),
            "rollback must restore the previous disabled Bridge configuration"
        );

        cancellation.store(true, std::sync::atomic::Ordering::Release);
        assert!(supervisor.restart().is_err());
        assert!(
            !supervisor.is_running(),
            "cancelled restart must leave the previous child stopped"
        );

        supervisor.shutdown();
        assert!(!supervisor.is_ready());

        let _ = fs::remove_dir_all(&data_dir);
    }

    #[test]
    fn owner_task_queue_request_paths_are_strictly_allowlisted() {
        use super::task_queue_request_allowed;

        assert!(task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue?limit=50&offset=0"
        ));
        assert!(task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-1/events?limit=100&offset=1000"
        ));
        assert!(!task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-1/events?limit=101&offset=0"
        ));
        assert!(!task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-1/events?limit=50&offset=1001"
        ));
        assert!(!task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-1/events?limit=50&offset=0&extra=1"
        ));
        assert!(task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-123"
        ));
        assert!(task_queue_request_allowed(
            "GET",
            "/owner/v1/task-queue/task-123/events"
        ));
        assert!(task_queue_request_allowed(
            "POST",
            "/owner/v1/task-queue/task-123/cancel"
        ));
        assert!(task_queue_request_allowed(
            "POST",
            "/owner/v1/task-queue/task-123/retry"
        ));

        for (method, path) in [
            ("POST", "/owner/v1/task-queue"),
            ("GET", "/owner/v1/task-queue"),
            ("GET", "/owner/v1/task-queue?limit=0&offset=0"),
            ("GET", "/owner/v1/task-queue?limit=101&offset=0"),
            ("GET", "/owner/v1/task-queue?limit=50&offset=1001"),
            ("GET", "/owner/v1/task-queue?limit=50&offset=0&extra=1"),
            ("GET", "/owner/v1/task-queue/../secrets"),
            ("GET", "/owner/v1/task-queue/task-123/cancel"),
            ("POST", "/owner/v1/task-queue/task-123/events"),
            ("POST", "/owner/v1/task-queue/task-123/unknown"),
            ("DELETE", "/owner/v1/task-queue/task-123"),
            ("GET", "/owner/v1/tasks"),
        ] {
            assert!(
                !task_queue_request_allowed(method, path),
                "unexpectedly allowed {method} {path}"
            );
        }
    }

    #[test]
    fn task_queue_post_transport_errors_distinguish_unknown_outcomes() {
        assert!(super::task_queue_transport_error("POST", true, "timed out")
            .starts_with("task_outcome_unknown"));
        assert!(
            super::task_queue_transport_error("POST", false, "connect failed")
                .starts_with("core_unavailable")
        );
        assert!(
            super::task_queue_transport_error("GET", true, "response incomplete")
                .starts_with("core_unavailable")
        );
    }

    #[test]
    fn task_queue_transport_limits_are_bounded_and_separate_from_model_generation() {
        let limits = super::RequestLimits::task_queue();
        assert_eq!(limits.max_request_body_bytes, 4 * 1024);
        assert_eq!(limits.max_response_body_bytes, 64 * 1024);
        assert_eq!(limits.write_timeout, Duration::from_secs(4));
        assert_eq!(limits.response_timeout, Duration::from_secs(7));
        assert!(!limits.model_generation);
    }

    #[test]
    fn model_generation_transport_limits_are_exact_and_do_not_widen_other_routes() {
        let standard = super::RequestLimits::standard("/owner/v1/model/generate");
        let model = super::RequestLimits::model_generation();
        assert_eq!(standard.max_request_body_bytes, 16 * 1024);
        assert_eq!(standard.max_response_body_bytes, 16 * 1024);
        assert_eq!(standard.response_timeout, Duration::from_secs(4));
        assert_eq!(model.max_request_body_bytes, 1024 * 1024);
        assert_eq!(model.max_response_body_bytes, 6 * 1024 * 1024 + 4096);
        assert_eq!(model.write_timeout, Duration::from_secs(15));
        assert_eq!(model.response_timeout, Duration::from_secs(600));

        let address: SocketAddr = format!("{LOOPBACK_HOST}:1")
            .parse()
            .expect("loopback address");
        let secret = b"a".repeat(64);
        let oversized_standard = super::request_core(
            address,
            &secret,
            "POST",
            "/owner/v1/model/generate",
            None,
            Some(b"owner-session"),
            Some(&vec![b'x'; 16 * 1024 + 1]),
            None,
        );
        assert!(
            matches!(oversized_standard, Err(error) if error == "local Core request body is too large")
        );

        let oversized_model = super::request_core_inner(
            address,
            None,
            &secret,
            "POST",
            "/owner/v1/model/generate",
            None,
            Some(b"owner-session"),
            Some(&vec![b'x'; 1024 * 1024 + 1]),
            None,
            model,
            None,
        );
        assert!(
            matches!(oversized_model, Err(error) if error == "local Core request body is too large")
        );

        let wrong_route = super::request_core_inner(
            address,
            None,
            &secret,
            "POST",
            "/owner/v1/tasks",
            None,
            Some(b"owner-session"),
            Some(b"{}"),
            None,
            model,
            None,
        );
        assert!(
            matches!(wrong_route, Err(error) if error == "invalid local model-generation request")
        );
    }

    #[test]
    fn model_generation_transport_accepts_a_body_larger_than_the_standard_core_limit() {
        let listener =
            TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind model transport listener");
        let address = listener.local_addr().expect("model transport address");
        let secret = b"a".repeat(64);
        let server_secret = secret.clone();
        let server = thread::spawn(move || {
            let (stream, _) = listener.accept().expect("accept model request");
            let mut reader = BufReader::with_capacity(1, stream);
            let mut request_line = String::new();
            reader
                .read_line(&mut request_line)
                .expect("read challenge request line");
            let nonce_hex = request_line
                .split("nonce=")
                .nth(1)
                .and_then(|value| value.split_ascii_whitespace().next())
                .expect("challenge nonce");
            let nonce = super::decode_hex(nonce_hex).expect("decode challenge nonce");
            loop {
                let mut header = String::new();
                reader
                    .read_line(&mut header)
                    .expect("read challenge header");
                if header == "\r\n" {
                    break;
                }
            }
            let mut mac = Hmac::<Sha256>::new_from_slice(&server_secret).expect("HMAC key");
            mac.update(&nonce);
            let proof = super::hex_encode(&mac.finalize().into_bytes());
            let challenge_body = format!("{{\"proof\":\"{proof}\"}}");
            write!(
                reader.get_mut(),
                "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: keep-alive\r\n\r\n{}",
                challenge_body.len(),
                challenge_body
            )
            .expect("write process identity challenge");

            let mut generation_line = String::new();
            reader
                .read_line(&mut generation_line)
                .expect("read generation request line");
            assert_eq!(
                generation_line,
                "POST /owner/v1/model/generate HTTP/1.1\r\n"
            );
            let mut content_length = None;
            let mut saw_owner_session = false;
            loop {
                let mut header = String::new();
                reader
                    .read_line(&mut header)
                    .expect("read generation header");
                if header == "\r\n" {
                    break;
                }
                if let Some(value) = header.strip_prefix("Content-Length: ") {
                    content_length = value.trim().parse::<usize>().ok();
                }
                if header == "Authorization: Bearer owner-session\r\n" {
                    saw_owner_session = true;
                }
            }
            assert!(saw_owner_session);
            let length = content_length.expect("generation content length");
            assert_eq!(length, 32 * 1024);
            let mut body = vec![0_u8; length];
            reader.read_exact(&mut body).expect("read generation body");
            assert_eq!(body.len(), 32 * 1024);
            let response_body = b"ok";
            write!(
                reader.get_mut(),
                "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                response_body.len(),
                std::str::from_utf8(response_body).expect("response is UTF-8")
            )
            .expect("write model response");
        });

        let context = super::CoreRequestContext {
            address,
            bridge_secret: Secret::new(secret),
        };
        let response = context
            .request_model_generation(
                b"owner-session",
                &vec![b'x'; 32 * 1024],
                &AtomicBool::new(false),
            )
            .expect("model transport accepts a request above the standard 16 KiB limit");
        assert_eq!(response.status, 200);
        assert_eq!(response.body, b"ok");
        server.join().expect("join model transport server");
    }

    #[test]
    fn model_generation_response_reader_accepts_a_body_larger_than_the_standard_limit() {
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind model response listener");
        let address = listener.local_addr().expect("model response address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept model response reader");
            let body = vec![b'x'; 32 * 1024];
            write!(
                stream,
                "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            )
            .expect("write model response headers");
            stream.write_all(&body).expect("write model response body");
        });

        let stream = TcpStream::connect(address).expect("connect model response reader");
        let mut reader = BufReader::with_capacity(1, stream);
        let response = read_http_response_with_limits(
            &mut reader,
            Instant::now() + Duration::from_secs(2),
            RequestLimits::model_generation().max_response_body_bytes,
            None,
        )
        .expect("model response reader accepts a body above 16 KiB");
        assert_eq!(response.status, 200);
        assert_eq!(response.body.len(), 32 * 1024);
        assert!(response.body.iter().all(|byte| *byte == b'x'));
        server.join().expect("join model response server");
    }

    #[test]
    #[test]
    fn shared_read_paths_use_a_larger_but_bounded_response_limit() {
        for path in [
            "/owner/v1/projects?limit=100",
            "/owner/v1/tasks?limit=100&cursor=opaque_cursor",
            "/owner/v1/tasks/task-123",
        ] {
            let limits = request_limits_for_path(path);
            assert_eq!(limits.max_request_body_bytes, 4 * 1024);
            assert_eq!(
                limits.max_response_body_bytes,
                SHARED_READ_RESPONSE_BODY_LIMIT
            );
            assert_eq!(limits.response_timeout, Duration::from_secs(7));
            assert!(!limits.model_generation);
        }

        let ordinary = request_limits_for_path("/health/ready");
        assert_eq!(ordinary.max_response_body_bytes, 16 * 1024);
    }

    fn model_generation_request_writer_honors_deadline_and_cancellation() {
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind writer test listener");
        let address = listener.local_addr().expect("writer listener address");
        let mut stream = TcpStream::connect(address).expect("connect writer test client");

        let cancelled = AtomicBool::new(true);
        let error = super::write_request_bytes(
            &mut stream,
            b"private prompt",
            Some(Instant::now() + Duration::from_secs(1)),
            Some(&cancelled),
        )
        .expect_err("cancelled writes must stop before sending");
        assert!(error.contains("cancelled"));

        let error = super::write_request_bytes(
            &mut stream,
            b"private prompt",
            Some(Instant::now() - Duration::from_millis(1)),
            None,
        )
        .expect_err("expired write deadlines must fail closed");
        assert!(error.contains("timed out"));
    }

    #[test]
    fn model_generation_response_reader_observes_cancellation_promptly() {
        let listener = TcpListener::bind((LOOPBACK_HOST, 0)).expect("bind cancellation listener");
        let address = listener
            .local_addr()
            .expect("cancellation listener address");
        let server = thread::spawn(move || {
            let (_stream, _) = listener.accept().expect("accept cancellation client");
            thread::sleep(Duration::from_secs(1));
        });
        let stream = TcpStream::connect(address).expect("connect cancellation client");
        let mut reader = BufReader::with_capacity(1, stream);
        let cancelled = Arc::new(AtomicBool::new(false));
        let cancellation_signal = Arc::clone(&cancelled);
        let canceller = thread::spawn(move || {
            thread::sleep(Duration::from_millis(50));
            cancellation_signal.store(true, std::sync::atomic::Ordering::Release);
        });
        let started = std::time::Instant::now();
        let line = super::read_http_line(
            &mut reader,
            std::time::Instant::now() + Duration::from_secs(5),
            1024,
            Some(cancelled.as_ref()),
        );
        assert!(line.is_none());
        assert!(started.elapsed() < Duration::from_secs(1));
        canceller.join().expect("join cancellation signal");
        server.join().expect("join cancellation server");
    }
}
