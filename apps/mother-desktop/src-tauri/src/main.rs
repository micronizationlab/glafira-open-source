mod core_supervisor;
mod model_router_settings;
mod ui_preferences;

use std::{
    env,
    io::{Read, Write},
    net::SocketAddr,
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use tauri::{
    image::Image,
    menu::{Menu, MenuItem},
    path::BaseDirectory,
    tray::TrayIconBuilder,
    Manager, RunEvent, State,
};

use core_supervisor::{
    generate_random_secret, BridgeEnvironment, CoreHttpResponse, CoreRequestContext,
    CoreSupervisor, Secret,
};
use model_router_settings::ModelRouterSettings;
use zeroize::Zeroizing;

#[cfg(windows)]
use windows_sys::Win32::Foundation::{CloseHandle, LocalFree, WAIT_OBJECT_0, WAIT_TIMEOUT};
#[cfg(windows)]
use windows_sys::Win32::Security::Cryptography::{
    CryptProtectData, CryptProtectMemory, CryptUnprotectData, CryptUnprotectMemory,
    CRYPTPROTECTMEMORY_BLOCK_SIZE, CRYPTPROTECTMEMORY_SAME_PROCESS, CRYPTPROTECT_UI_FORBIDDEN,
    CRYPT_INTEGER_BLOB,
};
#[cfg(windows)]
use windows_sys::Win32::System::Threading::{
    CreateSemaphoreW, ReleaseSemaphore, WaitForSingleObject,
};

fn resolve_core_data_dir(
    local_app_data: Option<PathBuf>,
    user_home: Option<PathBuf>,
    fallback: Result<PathBuf, String>,
) -> Result<PathBuf, String> {
    if let Some(path) = local_app_data.filter(|path| !path.as_os_str().is_empty()) {
        return Ok(path.join("GLAFIRA").join("Mother"));
    }
    if let Some(home) = user_home.filter(|path| !path.as_os_str().is_empty()) {
        return Ok(home
            .join("AppData")
            .join("Local")
            .join("GLAFIRA")
            .join("Mother"));
    }
    fallback
}

fn bounded_diagnostic(diagnostic: &str) -> String {
    diagnostic.chars().take(500).collect()
}

fn parse_setup_owner_status(status: Result<CoreHttpResponse, String>) -> Option<bool> {
    match status {
        Ok(response) if response.status == 200 => parse_owner_initialized(&response.body).ok(),
        _ => None,
    }
}

fn retain_setup_token_unless_needed(
    setup_token: Option<Secret>,
    status: Result<CoreHttpResponse, String>,
) -> (Option<Secret>, bool) {
    match parse_setup_owner_status(status) {
        Some(true) => (None, true),
        Some(false) => (setup_token, true),
        None => (setup_token, false),
    }
}

fn core_status_from_probe(
    running_before: bool,
    ready: bool,
    running_after: bool,
    diagnostic: Option<&str>,
) -> String {
    if !running_before || !running_after {
        "stopped".to_string()
    } else if ready {
        "ready".to_string()
    } else {
        format!(
            "degraded: {}",
            bounded_diagnostic(diagnostic.unwrap_or("Core Lite is not ready"))
        )
    }
}

fn should_attempt_core_recovery(
    previously_ready: bool,
    process_running: bool,
    cancelled: bool,
    recovery_attempted: &AtomicBool,
) -> bool {
    if !previously_ready || process_running || cancelled {
        return false;
    }
    recovery_attempted
        .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
        .is_ok()
}

struct ActiveModelGeneration {
    request_id: String,
    cancelled: Arc<AtomicBool>,
}

fn cancel_active_model_generation(state: &CoreState, request_id: Option<&str>) -> bool {
    let active = state
        .active_model_generation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if let Some(active) = active.as_ref() {
        if request_id.is_none_or(|expected| expected == active.request_id.as_str()) {
            active.cancelled.store(true, Ordering::Release);
            return true;
        }
    }
    false
}

struct CoreState {
    supervisor: Mutex<Option<CoreSupervisor>>,
    active_model_generation: Mutex<Option<ActiveModelGeneration>>,
    api_address: Mutex<Option<SocketAddr>>,
    setup_token: Mutex<Option<Secret>>,
    setup_token_status_checked: AtomicBool,
    protected_owner_session_token: Mutex<Option<ProtectedSessionToken>>,
    pending_owner_recovery_id: Mutex<Option<ProtectedSessionToken>>,
    // A 410 tombstone retires the old operation without requiring immediate
    // deletion of its DPAPI file. The next explicit submission replaces it.
    expired_owner_recovery_marker: AtomicBool,
    pending_owner_recovery_path: Mutex<Option<PathBuf>>,
    pending_owner_recovery_logout_snapshot: Mutex<Option<Vec<Vec<u8>>>>,
    pending_owner_recovery_session_snapshot: Mutex<Option<Vec<u8>>>,
    pending_owner_recovery_login_snapshot: Mutex<Option<Vec<u8>>>,
    pending_owner_recovery_attempt_id: Mutex<Option<ProtectedSessionToken>>,
    pending_owner_login: Mutex<Option<PendingOwnerLogin>>,
    pending_owner_logout_tokens: Mutex<Vec<ProtectedSessionToken>>,
    desktop_instance_lock: Mutex<Option<DesktopInstanceLock>>,
    auth_operation: Mutex<()>,
    status_snapshot: Mutex<String>,
    cancellation: Arc<AtomicBool>,
    core_recovery_attempted: AtomicBool,
    startup_worker: Mutex<Option<JoinHandle<()>>>,
    status_worker: Mutex<Option<JoinHandle<()>>>,
    #[cfg(test)]
    refresh_status_test_hook: Mutex<Option<Box<dyn FnOnce() + Send>>>,
    #[cfg(test)]
    request_lock_test_hook: Mutex<Option<Box<dyn FnOnce() + Send>>>,
}

impl Default for CoreState {
    fn default() -> Self {
        Self {
            supervisor: Mutex::new(None),
            active_model_generation: Mutex::new(None),
            api_address: Mutex::new(None),
            setup_token: Mutex::new(None),
            setup_token_status_checked: AtomicBool::new(true),
            protected_owner_session_token: Mutex::new(None),
            pending_owner_recovery_id: Mutex::new(None),
            expired_owner_recovery_marker: AtomicBool::new(false),
            pending_owner_recovery_path: Mutex::new(None),
            pending_owner_recovery_logout_snapshot: Mutex::new(None),
            pending_owner_recovery_session_snapshot: Mutex::new(None),
            pending_owner_recovery_login_snapshot: Mutex::new(None),
            pending_owner_recovery_attempt_id: Mutex::new(None),
            pending_owner_login: Mutex::new(None),
            pending_owner_logout_tokens: Mutex::new(Vec::new()),
            desktop_instance_lock: Mutex::new(None),
            auth_operation: Mutex::new(()),
            status_snapshot: Mutex::new("starting".to_string()),
            cancellation: Arc::new(AtomicBool::new(false)),
            core_recovery_attempted: AtomicBool::new(false),
            startup_worker: Mutex::new(None),
            status_worker: Mutex::new(None),
            #[cfg(test)]
            refresh_status_test_hook: Mutex::new(None),
            #[cfg(test)]
            request_lock_test_hook: Mutex::new(None),
        }
    }
}

impl CoreState {
    fn set_pending_owner_recovery_path(&self, path: PathBuf) {
        *self
            .pending_owner_recovery_path
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(path);
    }

    fn release_desktop_instance_lock(&self) {
        self.desktop_instance_lock
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
    }

    fn ensure_desktop_instance_lock(&self, supervisor: &mut CoreSupervisor) -> Result<(), String> {
        if self
            .desktop_instance_lock
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        {
            return Ok(());
        }
        let response = supervisor.request("GET", "/auth/client-id", None, None, None, None)?;
        if response.status != 200 {
            return Err(response_error(&response));
        }
        let client_id = parse_desktop_client_id(&response.body)?;
        let lock = acquire_desktop_instance_lock(&client_id)?;
        *self
            .desktop_instance_lock
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(lock);
        Ok(())
    }

    fn set_starting(&self) {
        if !self.cancellation.load(Ordering::Acquire) {
            *self
                .status_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()) = "starting".to_string();
        }
    }

    fn retain_supervisor_if_empty(&self, supervisor: CoreSupervisor) {
        let mut guard = self
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if guard.is_none() {
            *guard = Some(supervisor);
        } else {
            drop(guard);
            drop(supervisor);
        }
    }

    fn set_supervisor(&self, mut supervisor: CoreSupervisor) {
        if self.cancellation.load(Ordering::Acquire) {
            if !supervisor.shutdown() {
                self.retain_supervisor_if_empty(supervisor);
                *self
                    .status_snapshot
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = "shutdown_incomplete".to_string();
            }
            return;
        }
        let address = supervisor.address();
        let mut setup_token = supervisor.take_setup_token();
        let running_before = supervisor.is_running();
        let ready = running_before && supervisor.is_ready();
        let mut instance_lock_error = None;
        if ready {
            if let Err(error) = self.ensure_desktop_instance_lock(&mut supervisor) {
                if error.starts_with("Another GLAFIRA Desktop process") {
                    if !supervisor.shutdown() {
                        self.retain_supervisor_if_empty(supervisor);
                    }
                    self.set_unavailable(error);
                    return;
                }
                instance_lock_error = Some(error);
            }
        }
        let mut setup_status_checked = setup_token.is_none();
        if ready && setup_token.is_some() {
            // Core consumes a fresh bootstrap token during startup when an
            // owner already exists. Confirm that state before retaining a
            // stale Desktop-side copy in memory.
            let setup_status =
                supervisor.request("GET", "/auth/setup/status", None, None, None, None);
            (setup_token, setup_status_checked) =
                retain_setup_token_unless_needed(setup_token, setup_status);
        }
        self.setup_token_status_checked
            .store(setup_status_checked, Ordering::Release);
        let running_after = supervisor.is_running();
        let lock_ready = self
            .desktop_instance_lock
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        let ready = ready && lock_ready;
        let diagnostic = instance_lock_error.or_else(|| {
            if running_before && running_after && !ready {
                Some(supervisor.diagnostic())
            } else {
                None
            }
        });
        let initial_status =
            core_status_from_probe(running_before, ready, running_after, diagnostic.as_deref());
        if self.cancellation.load(Ordering::Acquire) {
            if !supervisor.shutdown() {
                self.retain_supervisor_if_empty(supervisor);
                *self
                    .status_snapshot
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = "shutdown_incomplete".to_string();
            } else {
                self.release_desktop_instance_lock();
            }
            return;
        }
        let mut setup_guard = self
            .setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let mut supervisor_guard = self
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if self.cancellation.load(Ordering::Acquire) {
            drop(supervisor_guard);
            drop(setup_guard);
            if !supervisor.shutdown() {
                self.retain_supervisor_if_empty(supervisor);
                *self
                    .status_snapshot
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = "shutdown_incomplete".to_string();
            } else {
                self.release_desktop_instance_lock();
            }
            return;
        }
        *setup_guard = setup_token;
        *self
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(address);
        *supervisor_guard = Some(supervisor);
        drop(supervisor_guard);
        drop(setup_guard);
        let mut status_guard = self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if self.cancellation.load(Ordering::Acquire) {
            *status_guard = "shutting_down".to_string();
        } else {
            *status_guard = initial_status;
        }
    }

    fn refresh_after_supervisor_restart(&self) -> Result<(), String> {
        let refreshed = (|| {
            let mut supervisor_guard = self
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let supervisor = supervisor_guard
                .as_mut()
                .ok_or_else(|| "Core Lite supervisor is unavailable after restart".to_string())?;
            if !supervisor.is_running() || !supervisor.is_ready() {
                return Err(supervisor.diagnostic());
            }
            let mut setup_token = supervisor.take_setup_token();
            let mut setup_status_checked = setup_token.is_none();
            if setup_token.is_some() {
                let setup_status =
                    supervisor.request("GET", "/auth/setup/status", None, None, None, None);
                (setup_token, setup_status_checked) =
                    retain_setup_token_unless_needed(setup_token, setup_status);
            }
            Ok((supervisor.address(), setup_token, setup_status_checked))
        })();

        match refreshed {
            Ok((address, setup_token, setup_status_checked)) => {
                *self
                    .setup_token
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = setup_token;
                self.setup_token_status_checked
                    .store(setup_status_checked, Ordering::Release);
                *self
                    .api_address
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = Some(address);
                *self
                    .status_snapshot
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = "ready".to_string();
                Ok(())
            }
            Err(diagnostic) => {
                *self
                    .api_address
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = None;
                *self
                    .status_snapshot
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) =
                    format!("unavailable: {}", bounded_diagnostic(&diagnostic));
                Err(diagnostic)
            }
        }
    }

    fn set_unavailable(&self, diagnostic: String) {
        *self
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = None;
        self.setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        let mut supervisor_guard = self
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let core_stopped = if let Some(supervisor) = supervisor_guard.as_mut() {
            supervisor.shutdown()
        } else {
            true
        };
        if core_stopped {
            supervisor_guard.take();
        }
        drop(supervisor_guard);
        if core_stopped {
            self.release_desktop_instance_lock();
        }
        let status = if !core_stopped {
            format!("shutdown_incomplete: {}", bounded_diagnostic(&diagnostic))
        } else if self.cancellation.load(Ordering::Acquire) {
            "stopped".to_string()
        } else {
            format!("unavailable: {}", bounded_diagnostic(&diagnostic))
        };
        *self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = status;
    }

    fn set_stopped(&self, diagnostic: String) {
        *self
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = None;
        self.setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        let core_stopped = if let Some(supervisor) = self
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .as_mut()
        {
            supervisor.shutdown()
        } else {
            true
        };
        if core_stopped {
            self.release_desktop_instance_lock();
        }
        let status = if core_stopped {
            format!("stopped: {}", bounded_diagnostic(&diagnostic))
        } else {
            format!("shutdown_incomplete: {}", bounded_diagnostic(&diagnostic))
        };
        *self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = status;
    }

    fn set_startup_worker(&self, worker: JoinHandle<()>) {
        *self
            .startup_worker
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(worker);
    }

    fn start_status_monitor(&self, app: tauri::AppHandle) {
        let cancellation = self.cancellation.clone();
        let worker = thread::spawn(move || {
            while !cancellation.load(Ordering::Acquire) {
                app.state::<Arc<CoreState>>().refresh_status();
                for _ in 0..10 {
                    if cancellation.load(Ordering::Acquire) {
                        return;
                    }
                    thread::sleep(Duration::from_millis(200));
                }
            }
        });
        *self
            .status_worker
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(worker);
    }

    fn refresh_status(&self) {
        if self.cancellation.load(Ordering::Acquire) {
            *self
                .status_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()) = "stopped".to_string();
            return;
        }

        let previously_ready = self.status() == "ready";
        let needs_setup_check = !self.setup_token_status_checked.load(Ordering::Acquire)
            && self
                .setup_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .is_some();
        let setup_auth_operation = if needs_setup_check {
            Some(
                self.auth_operation
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()),
            )
        } else {
            None
        };
        let should_check_setup = setup_auth_operation.is_some()
            && !self.setup_token_status_checked.load(Ordering::Acquire)
            && self
                .setup_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .is_some();
        let mut setup_status_response = None;
        let mut instance_lock_error = None;
        let mut absent_supervisor_snapshot = None;
        let mut recovery_succeeded = false;
        let mut recovery_error = None;
        let mut next = {
            let mut guard = self
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            if let Some(supervisor) = guard.as_mut() {
                let running_before = supervisor.is_running();
                if should_attempt_core_recovery(
                    previously_ready,
                    running_before,
                    self.cancellation.load(Ordering::Acquire),
                    &self.core_recovery_attempted,
                ) {
                    match supervisor.restart_after_unexpected_exit() {
                        Ok(()) => {
                            recovery_succeeded = true;
                            "ready".to_string()
                        }
                        Err(error) => {
                            recovery_error = Some(error);
                            "stopped".to_string()
                        }
                    }
                } else {
                    let ready = running_before && supervisor.is_ready();
                    if ready
                        && self
                            .desktop_instance_lock
                            .lock()
                            .unwrap_or_else(|error| error.into_inner())
                            .is_none()
                    {
                        if let Err(error) = self.ensure_desktop_instance_lock(supervisor) {
                            instance_lock_error = Some(error);
                        }
                    }
                    if ready && should_check_setup {
                        setup_status_response = Some(supervisor.request(
                            "GET",
                            "/auth/setup/status",
                            None,
                            None,
                            None,
                            None,
                        ));
                    }
                    let running_after = supervisor.is_running();
                    if should_attempt_core_recovery(
                        previously_ready,
                        running_after,
                        self.cancellation.load(Ordering::Acquire),
                        &self.core_recovery_attempted,
                    ) {
                        // The child may exit while the readiness probe is in
                        // flight. Re-check liveness after the probe so that
                        // this race follows the same bounded recovery path.
                        match supervisor.restart_after_unexpected_exit() {
                            Ok(()) => {
                                recovery_succeeded = true;
                                "ready".to_string()
                            }
                            Err(error) => {
                                recovery_error = Some(error);
                                "stopped".to_string()
                            }
                        }
                    } else {
                        let lock_ready = self
                            .desktop_instance_lock
                            .lock()
                            .unwrap_or_else(|error| error.into_inner())
                            .is_some();
                        let ready = ready && lock_ready;
                        let diagnostic = instance_lock_error.clone().or_else(|| {
                            if running_before && running_after && !ready {
                                Some(supervisor.diagnostic())
                            } else {
                                None
                            }
                        });
                        core_status_from_probe(
                            running_before,
                            ready,
                            running_after,
                            diagnostic.as_deref(),
                        )
                    }
                }
            } else {
                // Reconcile the no-supervisor state, but publish it only if no
                // startup worker has replaced this snapshot in the meantime.
                let current = self.status();
                absent_supervisor_snapshot = Some(current.clone());
                current
            }
        };
        #[cfg(test)]
        if absent_supervisor_snapshot.is_some() {
            if let Some(hook) = self
                .refresh_status_test_hook
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take()
            {
                hook();
            }
        }
        if recovery_succeeded {
            drop(setup_auth_operation);
            if let Err(error) = self.refresh_after_supervisor_restart() {
                self.set_unavailable(format!(
                    "Core Lite exited unexpectedly; recovery readiness failed: {error}"
                ));
            }
            return;
        }
        if let Some(error) = recovery_error {
            drop(setup_auth_operation);
            self.set_unavailable(format!(
                "Core Lite exited unexpectedly; the bounded recovery attempt failed: {error}"
            ));
            return;
        }
        if let Some(error) = instance_lock_error {
            if error.starts_with("Another GLAFIRA Desktop process") {
                self.set_unavailable(error);
                return;
            }
        }
        if let Some(response) = setup_status_response {
            if let Some(owner_initialized) = parse_setup_owner_status(response) {
                self.setup_token_status_checked
                    .store(true, Ordering::Release);
                if owner_initialized {
                    self.setup_token
                        .lock()
                        .unwrap_or_else(|error| error.into_inner())
                        .take();
                }
            }
        }
        drop(setup_auth_operation);
        if next == "stopped" {
            let _auth_operation = self
                .auth_operation
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            *self
                .api_address
                .lock()
                .unwrap_or_else(|error| error.into_inner()) = None;
            self.setup_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take();
            self.protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take();
            self.pending_owner_login
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take();
            let mut supervisor_guard = self
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let core_stopped = if let Some(supervisor) = supervisor_guard.as_mut() {
                supervisor.shutdown()
            } else {
                true
            };
            if core_stopped {
                supervisor_guard.take();
            }
            drop(supervisor_guard);
            if core_stopped {
                self.release_desktop_instance_lock();
            } else {
                next = "shutdown_incomplete".to_string();
            }
        }
        self.publish_status_if_unchanged(absent_supervisor_snapshot.as_deref(), next);
    }

    fn status(&self) -> String {
        self.status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone()
    }

    fn publish_status_if_unchanged(&self, expected: Option<&str>, next: String) {
        let mut snapshot = self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if expected.is_some_and(|expected| snapshot.as_str() != expected) {
            return;
        }
        *snapshot = next;
    }

    fn shutdown(&self) {
        self.cancellation.store(true, Ordering::Release);
        cancel_active_model_generation(self, None);

        // Workers are given one shared bounded deadline. If startup or
        // monitoring is still active, retain their JoinHandles in CoreState;
        // the process-job kill-on-close boundary remains the final fallback.
        let worker_deadline = Instant::now() + SHUTDOWN_STARTUP_WORKER_DRAIN_TIMEOUT;
        let status_worker_finished = join_worker_before(&self.status_worker, worker_deadline);
        let startup_worker_finished = join_worker_before(&self.startup_worker, worker_deadline);
        if !status_worker_finished || !startup_worker_finished {
            eprintln!("Desktop shutdown worker deadline reached; Core cleanup will use process containment");
            *self
                .status_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()) = "shutdown_incomplete".to_string();
            return;
        }

        // Give an in-flight authentication operation a short grace period.
        // If it outlives that period, the supervisor mutex becomes a barrier:
        // core_request_inner re-checks cancellation after acquiring the mutex,
        // so no queued request can start behind the barrier. Waiting for the
        // auth mutex after that barrier captures any token published by the
        // operation that was already in flight before credentials are drained.
        let auth_deadline = Instant::now() + Duration::from_secs(20);
        let auth_operation = loop {
            match self.auth_operation.try_lock() {
                Ok(guard) => break Some(guard),
                Err(std::sync::TryLockError::Poisoned(error)) => break Some(error.into_inner()),
                Err(std::sync::TryLockError::WouldBlock) if Instant::now() < auth_deadline => {
                    thread::sleep(Duration::from_millis(10));
                }
                Err(std::sync::TryLockError::WouldBlock) => break None,
            }
        };
        // Never wait indefinitely for authentication after the grace period.
        // If it is still active, skip credential revocation but continue to
        // acquire the supervisor and stop/reap the child process.
        let _auth_operation = auth_operation;
        let protected_session_token = if _auth_operation.is_some() {
            self.protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take()
        } else {
            None
        };
        let pending_owner_login = if _auth_operation.is_some() {
            self.pending_owner_login
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take()
        } else {
            None
        };
        let pending_owner_logout_tokens = if _auth_operation.is_some() {
            std::mem::take(
                &mut *self
                    .pending_owner_logout_tokens
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()),
            )
        } else {
            Vec::new()
        };
        let mut session_tokens = Vec::with_capacity(2 + pending_owner_logout_tokens.len());
        if let Some(token) = protected_session_token
            .as_ref()
            .and_then(|token| unprotect_session_token(token).ok())
        {
            session_tokens.push(token);
        }
        if let Some(token) = pending_owner_login
            .as_ref()
            .and_then(|pending| unprotect_session_token(&pending.protected_token).ok())
        {
            session_tokens.push(token);
        }
        for protected_token in &pending_owner_logout_tokens {
            if let Ok(token) = unprotect_session_token(protected_token) {
                session_tokens.push(token);
            }
        }
        let previously_incomplete = self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .as_str()
            == "shutdown_incomplete";
        let mut core_stopped = !previously_incomplete;
        let mut supervisor_guard = self
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if let Some(supervisor) = supervisor_guard.as_mut() {
            // Logout has the normal four-second Core deadline. Retry one
            // transient transport/overload failure for each retained credential.
            for token in &session_tokens {
                revoke_session_during_shutdown(supervisor, token);
            }
            core_stopped = supervisor.shutdown();
            if core_stopped {
                supervisor_guard.take();
            } else {
                eprintln!("Desktop shutdown incomplete; retaining Core process and reader handles");
            }
        }
        drop(supervisor_guard);
        *self
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = None;
        self.setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take();
        self.pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clear();
        if core_stopped {
            self.release_desktop_instance_lock();
        }
        *self
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = if core_stopped {
            "stopped".to_string()
        } else {
            "shutdown_incomplete".to_string()
        };
    }
}

impl Drop for CoreState {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn core_request(
    state: &CoreState,
    method: &str,
    path: &str,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
) -> Result<CoreHttpResponse, String> {
    core_request_inner(
        state,
        method,
        path,
        setup_token,
        session_token,
        body,
        None,
        false,
    )
}

fn core_request_with_idempotency_key(
    state: &CoreState,
    method: &str,
    path: &str,
    body: Option<&[u8]>,
    idempotency_key: &[u8],
) -> Result<CoreHttpResponse, String> {
    core_request_inner(
        state,
        method,
        path,
        None,
        None,
        body,
        Some(idempotency_key),
        false,
    )
}

fn core_request_for_auth_cleanup(
    state: &CoreState,
    method: &str,
    path: &str,
    session_token: &[u8],
    body: Option<&[u8]>,
) -> Result<CoreHttpResponse, String> {
    if method != "POST" || path != "/auth/logout" {
        return Err("Unsupported Desktop authentication cleanup request".to_string());
    }
    core_request_inner(
        state,
        method,
        path,
        None,
        Some(session_token),
        body,
        None,
        true,
    )
}

fn core_request_inner(
    state: &CoreState,
    method: &str,
    path: &str,
    setup_token: Option<&[u8]>,
    session_token: Option<&[u8]>,
    body: Option<&[u8]>,
    idempotency_key: Option<&[u8]>,
    allow_during_shutdown: bool,
) -> Result<CoreHttpResponse, String> {
    // Shutdown rejects new authentication IPC. The only exception is a bounded
    // commit/cancel reconciliation for a login request that was already sent.
    if !allow_during_shutdown && state.cancellation.load(Ordering::Acquire) {
        return Err("Core shutdown is in progress".to_string());
    }
    let mut supervisor = state
        .supervisor
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    #[cfg(test)]
    if !allow_during_shutdown {
        if let Some(hook) = state
            .request_lock_test_hook
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take()
        {
            hook();
        }
    }
    // Re-check under the same mutex used by shutdown's barrier. A request that
    // passed the fast check before cancellation cannot slip in behind it.
    if !allow_during_shutdown && state.cancellation.load(Ordering::Acquire) {
        return Err("Core shutdown is in progress".to_string());
    }
    let supervisor = supervisor
        .as_mut()
        .ok_or_else(|| "Core Lite is not ready".to_string())?;
    supervisor.request(
        method,
        path,
        setup_token,
        session_token,
        body,
        idempotency_key,
    )
}

fn response_error(response: &CoreHttpResponse) -> String {
    match response.status {
        401 => "Неверный пароль или сессия истекла".to_string(),
        403 => "Токен первичной настройки недействителен".to_string(),
        409 => "Учётная запись владельца уже создана".to_string(),
        429 => "Слишком много попыток. Повторите позже".to_string(),
        503 => "Настройка владельца недоступна или уже завершена".to_string(),
        status => format!("Core Lite вернул ошибку HTTP {status}"),
    }
}

fn ensure_no_pending_owner_login(has_pending_login: bool) -> Result<(), String> {
    if has_pending_login {
        Err(
            "A previous owner login is unresolved; retry session revocation before signing in."
                .to_string(),
        )
    } else {
        Ok(())
    }
}

fn is_rfc3339_datetime(value: &str) -> bool {
    let bytes = value.as_bytes();
    if bytes.len() < 20 || !bytes.is_ascii() {
        return false;
    }
    let digits = |range: std::ops::Range<usize>| -> Option<u32> {
        let slice = bytes.get(range)?;
        if slice.iter().all(u8::is_ascii_digit) {
            std::str::from_utf8(slice).ok()?.parse().ok()
        } else {
            None
        }
    };
    if bytes.get(4) != Some(&b'-')
        || bytes.get(7) != Some(&b'-')
        || bytes.get(10) != Some(&b'T')
        || bytes.get(13) != Some(&b':')
        || bytes.get(16) != Some(&b':')
    {
        return false;
    }
    let (Some(year), Some(month), Some(day), Some(hour), Some(minute), Some(second)) = (
        digits(0..4),
        digits(5..7),
        digits(8..10),
        digits(11..13),
        digits(14..16),
        digits(17..19),
    ) else {
        return false;
    };
    let leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    let days = match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if leap => 29,
        2 => 28,
        _ => return false,
    };
    if day == 0 || day > days || hour > 23 || minute > 59 || second > 60 {
        return false;
    }
    let mut index = 19;
    if bytes.get(index) == Some(&b'.') {
        index += 1;
        let start = index;
        while bytes.get(index).is_some_and(u8::is_ascii_digit) {
            index += 1;
        }
        if index == start {
            return false;
        }
    }
    match bytes.get(index) {
        Some(&b'Z') => index += 1,
        Some(&b'+') | Some(&b'-') => {
            index += 1;
            if index + 5 != bytes.len()
                || bytes.get(index + 2) != Some(&b':')
                || !bytes[index..index + 2].iter().all(u8::is_ascii_digit)
                || !bytes[index + 3..index + 5].iter().all(u8::is_ascii_digit)
            {
                return false;
            }
            let offset_hour = digits(index..index + 2).unwrap_or(24);
            let offset_minute = digits(index + 3..index + 5).unwrap_or(60);
            if offset_hour > 23 || offset_minute > 59 {
                return false;
            }
            index += 5;
        }
        _ => return false,
    }
    index == bytes.len()
}

fn parse_owner_recovery_count(body: &[u8], expected_recovery_id: &str) -> Result<usize, String> {
    let mut payload: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "owner_recovery_outcome_unknown: Core Lite returned an invalid session recovery response".to_string())?;
    if !payload.is_object() {
        return Err(
            "owner_recovery_outcome_unknown: Core Lite returned a malformed recovery receipt"
                .to_string(),
        );
    }
    // serde_json allocates the echoed capability separately from the response
    // buffer. Remove and wipe that allocation before any validation can return.
    let mut echoed_id = payload
        .as_object_mut()
        .and_then(|object| object.remove("recovery_id"));
    let recovery_id_matches = matches!(
        echoed_id.as_ref(),
        Some(serde_json::Value::String(value)) if value.as_bytes() == expected_recovery_id.as_bytes()
    );
    if let Some(serde_json::Value::String(value)) = echoed_id.as_mut() {
        // String's bytes are valid UTF-8; zero bytes remain valid for wiping.
        for byte in unsafe { value.as_bytes_mut() } {
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        std::sync::atomic::compiler_fence(Ordering::SeqCst);
    }
    drop(echoed_id);

    let status_committed =
        payload.get("status").and_then(serde_json::Value::as_str) == Some("committed");
    let completion_valid = payload
        .get("completed_at")
        .and_then(serde_json::Value::as_str)
        .is_some_and(is_rfc3339_datetime);
    let revoked = payload
        .get("revoked_sessions")
        .and_then(serde_json::Value::as_u64);
    if !status_committed {
        return Err(
            "owner_recovery_outcome_unknown: Core Lite did not confirm a committed recovery"
                .to_string(),
        );
    }
    if !recovery_id_matches {
        return Err(
            "owner_recovery_outcome_unknown: Core Lite returned a receipt for another operation"
                .to_string(),
        );
    }
    if !completion_valid {
        return Err(
            "owner_recovery_outcome_unknown: Core Lite returned an invalid recovery completion time"
                .to_string(),
        );
    }
    let revoked = revoked.ok_or_else(|| {
        "owner_recovery_outcome_unknown: Core Lite omitted the recovered session count".to_string()
    })?;
    usize::try_from(revoked).map_err(|_| {
        "owner_recovery_outcome_unknown: Core Lite returned an invalid recovered session count"
            .to_string()
    })
}

fn owner_recovery_status_body(response: CoreHttpResponse) -> Result<Option<Secret>, String> {
    if response.status == 404 {
        return Ok(None);
    }
    if response.status != 200 {
        return Err(format!(
            "owner_recovery_outcome_unknown: {}",
            login_response_error(&response)
        ));
    }
    Ok(Some(Secret::new(response.body)))
}

fn require_owner_recovery_status_receipt(response: CoreHttpResponse) -> Result<Secret, String> {
    owner_recovery_status_body(response)?.ok_or_else(|| {
        "owner_recovery_pending: The original recovery has no committed receipt yet".to_string()
    })
}

fn retire_recovery_covered_owner_session(state: &CoreState) {
    let Some(snapshot) = state
        .pending_owner_recovery_session_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
    else {
        return;
    };
    let mut active = state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if active
        .as_ref()
        .is_some_and(|token| token.ciphertext.as_bytes() == snapshot.as_slice())
    {
        active.take();
    }
    drop(active);
    // Logout may have moved the captured active token into the retry queue
    // while a recovery outcome was unknown. It is still covered by the same
    // committed operation and must be retired without decrypting it.
    state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .retain(|token| token.ciphertext.as_bytes() != snapshot.as_slice());
}

fn retire_recovery_covered_pending_login(state: &CoreState) {
    let Some(snapshot) = state
        .pending_owner_recovery_login_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
    else {
        return;
    };
    let mut pending_login = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if pending_login
        .as_ref()
        .is_some_and(|login| login.protected_token.ciphertext.as_bytes() == snapshot.as_slice())
    {
        pending_login.take();
    }
    drop(pending_login);
    // If an earlier cleanup moved this ambiguous login to the logout queue,
    // the receipt proves that the same captured credential was revoked.
    state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .retain(|token| token.ciphertext.as_bytes() != snapshot.as_slice());
}

fn retire_recovery_covered_logout_tokens(state: &CoreState) {
    let Some(snapshot) = state
        .pending_owner_recovery_logout_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
    else {
        return;
    };
    let mut pending = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    pending.retain(|token| {
        !snapshot
            .iter()
            .any(|ciphertext| ciphertext.as_slice() == token.ciphertext.as_bytes())
    });
}

fn finalize_owner_recovery(
    state: &CoreState,
    body: &[u8],
    expected_recovery_id: &str,
    preserve_newer_active_session: bool,
) -> Result<usize, String> {
    let revoked = parse_owner_recovery_count(body, expected_recovery_id)?;
    // A committed recovery revokes every session represented in the snapshot
    // captured before its first request. Remove those queued credentials by
    // protected-blob identity; retain anything added by a later session.
    retire_recovery_covered_logout_tokens(state);
    retire_recovery_covered_owner_session(state);
    retire_recovery_covered_pending_login(state);
    // A receipt can be replayed after the owner has already signed in again.
    // The recovered operation must not discard that newer, still-active session.
    if !preserve_newer_active_session {
        clear_owner_session(state);
        // A pending login created after this recovery began is outside the
        // operation's credential snapshot. Its commit outcome is independent:
        // leave it pending for the dedicated login reconciliation path rather
        // than letting this older receipt enqueue and revoke a newer session.
    }
    // Pending logout credentials may belong to a later login whose Core
    // commit succeeded but whose response was lost. Keep them until Core
    // confirms revocation; recovery replay cannot prove those sessions are dead.
    // Do not report recovery success while the durable operation marker
    // can still be restored after restart. If deletion fails, retain the ID
    // and require another receipt reconciliation before any fresh operation.
    clear_owner_recovery_id(state)
        .map_err(|error| format!("owner_recovery_committed_cleanup_pending: {error}"))?;
    Ok(revoked)
}

fn clear_expired_owner_recovery(state: &CoreState) -> Result<(), String> {
    // Core retains an expiry tombstone only for a previously committed receipt,
    // so the original operation's snapshot is safe to retire here as well.
    retire_recovery_covered_logout_tokens(state);
    retire_recovery_covered_owner_session(state);
    retire_recovery_covered_pending_login(state);
    // Do not make a new operation in this 410 handler. Retire the stale ID in
    // memory and mark the durable file as expired; the next explicit submit
    // must atomically replace that file with a fresh protected capability.
    state
        .pending_owner_recovery_id
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .pending_owner_recovery_attempt_id
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    // Best-effort deletion prevents an expired capability from being restored
    // and announced again after restart. The in-memory tombstone remains set
    // even if Windows denies deletion during this run.
    let path = state
        .pending_owner_recovery_path
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .clone();
    if let Some(path) = path {
        let _ = std::fs::remove_file(path);
    }
    state
        .expired_owner_recovery_marker
        .store(true, Ordering::Release);
    Ok(())
}

fn ensure_no_pending_owner_logout_tokens(pending_count: usize) -> Result<(), String> {
    if pending_count > 0 {
        Err("owner_logout_pending: A previous session revocation is pending; retry logout before signing in.".to_string())
    } else {
        Ok(())
    }
}

fn ensure_no_active_owner_session(has_active_session: bool) -> Result<(), String> {
    if has_active_session {
        Err("owner_login_active_session: an owner session is already active; confirm or revoke it before starting another login.".to_string())
    } else {
        Ok(())
    }
}

fn parse_owner_session_authenticated(body: &[u8]) -> Result<bool, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid session status".to_string())?;
    value
        .get("authenticated")
        .and_then(serde_json::Value::as_bool)
        .ok_or_else(|| "Core Lite returned an invalid session status".to_string())
}

fn cached_owner_session_is_active(response: &CoreHttpResponse) -> Result<bool, String> {
    match response.status {
        200 => parse_owner_session_authenticated(&response.body),
        401 => Ok(false),
        _ => Err(session_response_error(response)),
    }
}

fn cached_owner_session_status(state: &CoreState) -> Result<bool, String> {
    let token = {
        let token_guard = state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let Some(token) = token_guard.as_ref() else {
            return Ok(false);
        };
        unprotect_session_token(token)?
    };
    let response = core_request(
        state,
        "GET",
        "/auth/session",
        None,
        Some(token.as_bytes()),
        None,
    )?;
    cached_owner_session_is_active(&response)
}

fn parse_owner_pairing_challenge(body: &[u8]) -> Result<serde_json::Value, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid pairing challenge".to_string())?;
    let required_string = |field: &str| {
        value
            .get(field)
            .and_then(serde_json::Value::as_str)
            .filter(|value| !value.is_empty())
            .ok_or_else(|| "Core Lite returned an incomplete pairing challenge".to_string())
    };
    let bridge_enabled = value
        .get("bridge_enabled")
        .and_then(serde_json::Value::as_bool)
        .unwrap_or(false);
    if !bridge_enabled {
        return Err(
            "TLS Bridge is not configured; enable the Bridge listener before pairing".to_string(),
        );
    }

    let pairing_code = required_string("pairing_code")?;
    let challenge = required_string("challenge")?;
    let expires_at = required_string("expires_at")?;
    let bridge_url = required_string("bridge_url")?;
    let certificate_sha256 = required_string("certificate_sha256")?;

    let is_url_safe_token = |token: &str| {
        (32..=128).contains(&token.len())
            && token
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_')
    };
    if !is_url_safe_token(pairing_code) || !is_url_safe_token(challenge) {
        return Err("Core Lite returned an invalid pairing challenge".to_string());
    }
    let authority = bridge_url
        .strip_prefix("https://")
        .ok_or_else(|| "Core Lite returned an invalid Bridge endpoint".to_string())?;
    let address: SocketAddr = authority
        .parse()
        .map_err(|_| "Core Lite returned an invalid Bridge endpoint".to_string())?;
    if address.port() == 0
        || address.ip().is_loopback()
        || address.ip().is_unspecified()
        || address.ip().is_multicast()
    {
        return Err("Core Lite returned an unsafe Bridge endpoint".to_string());
    }

    let fingerprint = certificate_sha256
        .strip_prefix("sha256:")
        .ok_or_else(|| "Core Lite returned an invalid Bridge certificate pin".to_string())?;
    if fingerprint.len() != 64 || !fingerprint.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("Core Lite returned an invalid Bridge certificate pin".to_string());
    }
    if !expires_at.contains('T') {
        return Err("Core Lite returned an invalid pairing expiry".to_string());
    }

    Ok(serde_json::json!({
        "pairing_code": pairing_code,
        "challenge": challenge,
        "expires_at": expires_at,
        "bridge_url": bridge_url,
        "certificate_sha256": certificate_sha256,
    }))
}

fn parse_cancelled_pairings(body: &[u8]) -> Result<usize, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid pairing cancellation response".to_string())?;
    value
        .get("cancelled")
        .and_then(serde_json::Value::as_u64)
        .and_then(|count| usize::try_from(count).ok())
        .ok_or_else(|| "Core Lite returned an invalid pairing cancellation response".to_string())
}

fn session_response_error(response: &CoreHttpResponse) -> String {
    if response.status == 503 {
        "Core Lite временно занят. Повторите попытку позже".to_string()
    } else {
        response_error(response)
    }
}

fn login_response_error(response: &CoreHttpResponse) -> String {
    match response.status {
        409 => "Вход устарел или достигнут лимит сессий. Повторите вход.".to_string(),
        503 => "Вход временно недоступен. Повторите попытку позже".to_string(),
        _ => response_error(response),
    }
}

fn password_request_body(password: &str) -> Result<Secret, String> {
    let quoted =
        serde_json::to_string(password).map_err(|_| "cannot encode owner password".to_string())?;
    let quoted = Secret::new(quoted.into_bytes());
    let mut body = Vec::with_capacity(13 + quoted.as_bytes().len());
    body.extend_from_slice(b"{\"password\":");
    body.extend_from_slice(quoted.as_bytes());
    body.push(b'}');
    Ok(Secret::new(body))
}

fn generate_login_request_id() -> Result<String, String> {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let random = generate_random_secret(32)?;
    let mut encoded = Vec::with_capacity(64);
    for byte in random.as_bytes() {
        encoded.push(HEX[(byte >> 4) as usize]);
        encoded.push(HEX[(byte & 0x0f) as usize]);
    }
    String::from_utf8(encoded).map_err(|_| "cannot encode login request identifier".to_string())
}

fn login_request_body(password: &str, client_id: &str, request_id: &str) -> Result<Secret, String> {
    let quoted_password = Secret::new(
        serde_json::to_string(password)
            .map_err(|_| "cannot encode owner password".to_string())?
            .into_bytes(),
    );
    let quoted_client_id = Secret::new(
        serde_json::to_string(client_id)
            .map_err(|_| "cannot encode Desktop client identity".to_string())?
            .into_bytes(),
    );
    let quoted_request_id = Secret::new(
        serde_json::to_string(request_id)
            .map_err(|_| "cannot encode login request identifier".to_string())?
            .into_bytes(),
    );
    let mut body = Vec::with_capacity(
        48 + quoted_password.as_bytes().len()
            + quoted_client_id.as_bytes().len()
            + quoted_request_id.as_bytes().len(),
    );
    body.extend_from_slice(b"{\"password\":");
    body.extend_from_slice(quoted_password.as_bytes());
    body.extend_from_slice(b",\"client_id\":");
    body.extend_from_slice(quoted_client_id.as_bytes());
    body.extend_from_slice(b",\"request_id\":");
    body.extend_from_slice(quoted_request_id.as_bytes());
    body.push(b'}');
    Ok(Secret::new(body))
}

fn login_handoff_request_body(client_id: &str, request_id: &str) -> Result<Secret, String> {
    let quoted_client_id = Secret::new(
        serde_json::to_string(client_id)
            .map_err(|_| "cannot encode Desktop client identity".to_string())?
            .into_bytes(),
    );
    let quoted_request_id = Secret::new(
        serde_json::to_string(request_id)
            .map_err(|_| "cannot encode login request identifier".to_string())?
            .into_bytes(),
    );
    let mut body = Vec::with_capacity(
        32 + quoted_client_id.as_bytes().len() + quoted_request_id.as_bytes().len(),
    );
    body.extend_from_slice(b"{\"client_id\":");
    body.extend_from_slice(quoted_client_id.as_bytes());
    body.extend_from_slice(b",\"request_id\":");
    body.extend_from_slice(quoted_request_id.as_bytes());
    body.push(b'}');
    Ok(Secret::new(body))
}

fn cancel_pending_login(
    state: &CoreState,
    token: &Secret,
    client_id: &str,
    request_id: &str,
) -> Result<String, String> {
    let body = login_handoff_request_body(client_id, request_id)?;
    let mut last_error = None;
    for attempt in 0..2 {
        if attempt > 0 && state.cancellation.load(Ordering::Acquire) {
            return Err(last_error.unwrap_or_else(|| "Core shutdown is in progress".to_string()));
        }
        match core_request(
            state,
            "POST",
            "/auth/login/cancel",
            None,
            Some(token.as_bytes()),
            Some(body.as_bytes()),
        ) {
            Ok(response) if response.status == 401 => return Ok("not_found".to_string()),
            Ok(response) if response.status == 200 => {
                let payload: serde_json::Value =
                    serde_json::from_slice(&response.body).map_err(|_| {
                        "Core Lite returned an invalid login cancellation response".to_string()
                    })?;
                return payload
                    .get("state")
                    .and_then(serde_json::Value::as_str)
                    .map(str::to_string)
                    .ok_or_else(|| "Core Lite omitted the login cancellation state".to_string());
            }
            Ok(response) if attempt == 0 && matches!(response.status, 429 | 503) => {
                last_error = Some(login_response_error(&response));
                if state.cancellation.load(Ordering::Acquire) {
                    return Err("Core shutdown is in progress".to_string());
                }
                std::thread::sleep(Duration::from_millis(150));
            }
            Ok(response) => return Err(login_response_error(&response)),
            Err(error) if attempt == 0 => {
                last_error = Some(error);
                if state.cancellation.load(Ordering::Acquire) {
                    return Err("Core shutdown is in progress".to_string());
                }
                std::thread::sleep(Duration::from_millis(150));
            }
            Err(error) => return Err(error),
        }
    }
    Err(last_error.unwrap_or_else(|| "Desktop login cancellation did not complete".to_string()))
}

fn store_pending_owner_login(
    state: &CoreState,
    pending_login: PendingOwnerLogin,
) -> Result<(), String> {
    let mut pending = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if state.cancellation.load(Ordering::Acquire) {
        return Err("Core shutdown is in progress".to_string());
    }
    if pending.is_some() {
        return Err("A previous Desktop login is still awaiting reconciliation".to_string());
    }
    *pending = Some(pending_login);
    Ok(())
}

fn clear_pending_owner_login(state: &CoreState) {
    state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
}

fn queue_pending_owner_login_for_logout(state: &CoreState) -> Result<(), String> {
    let pending = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
        .ok_or_else(|| "Desktop pending login state is unavailable".to_string())?;
    state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .push(pending.protected_token);
    Ok(())
}

fn promote_pending_owner_login(state: &CoreState) -> Result<(), String> {
    let pending = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
        .ok_or_else(|| "Desktop pending login state is unavailable".to_string())?;
    *state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = Some(pending.protected_token);
    Ok(())
}

fn reconcile_pending_owner_login(
    state: &CoreState,
    promote_committed: bool,
) -> Result<bool, String> {
    let mut pending_guard = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let Some(pending) = pending_guard.as_ref() else {
        return Ok(false);
    };
    let token = unprotect_session_token(&pending.protected_token)?;
    let cancellation_state =
        cancel_pending_login(state, &token, &pending.client_id, &pending.request_id)?;
    match cancellation_state.as_str() {
        "committed" => {
            let pending = pending_guard
                .take()
                .ok_or_else(|| "Desktop pending login state changed unexpectedly".to_string())?;
            drop(pending_guard);
            if promote_committed {
                *state
                    .protected_owner_session_token
                    .lock()
                    .unwrap_or_else(|error| error.into_inner()) = Some(pending.protected_token);
                Ok(true)
            } else {
                state
                    .pending_owner_logout_tokens
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .push(pending.protected_token);
                Ok(false)
            }
        }
        "cancelled" => {
            pending_guard.take();
            Ok(false)
        }
        "not_found" => {
            // The short-lived handoff record may have expired after a commit
            // whose reply was lost. Try the bearer token itself before
            // discarding the only local credential for that session.
            let response = core_request_for_auth_cleanup(
                state,
                "POST",
                "/auth/logout",
                token.as_bytes(),
                None,
            )?;
            match response.status {
                204 | 401 => {
                    pending_guard.take();
                    Ok(false)
                }
                _ => Err(session_response_error(&response)),
            }
        }
        other => Err(format!(
            "Core returned an unexpected pending-login state ({other})"
        )),
    }
}

fn revoke_pending_owner_logout_tokens(state: &CoreState) -> Result<(), String> {
    loop {
        let token = {
            let pending = state
                .pending_owner_logout_tokens
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(protected_token) = pending.first() else {
                return Ok(());
            };
            unprotect_session_token(protected_token)?
        };
        let response =
            core_request_for_auth_cleanup(state, "POST", "/auth/logout", token.as_bytes(), None)?;
        match response.status {
            204 | 401 => {
                state
                    .pending_owner_logout_tokens
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .remove(0);
            }
            _ => return Err(session_response_error(&response)),
        }
    }
}

fn commit_pending_login(
    state: &CoreState,
    token: &Secret,
    client_id: &str,
    request_id: &str,
) -> Result<(), String> {
    let body = login_handoff_request_body(client_id, request_id)?;
    let mut last_error = None;
    for attempt in 0..2 {
        if attempt > 0 && state.cancellation.load(Ordering::Acquire) {
            return Err(last_error.unwrap_or_else(|| "Core shutdown is in progress".to_string()));
        }
        match core_request(
            state,
            "POST",
            "/auth/login/commit",
            None,
            Some(token.as_bytes()),
            Some(body.as_bytes()),
        ) {
            Ok(response) if response.status == 200 => return Ok(()),
            Ok(response) if attempt == 0 && matches!(response.status, 429 | 503) => {
                last_error = Some(login_response_error(&response));
                if state.cancellation.load(Ordering::Acquire) {
                    return Err("Core shutdown is in progress".to_string());
                }
                std::thread::sleep(Duration::from_millis(150));
            }
            Ok(response) => return Err(login_response_error(&response)),
            Err(error) if attempt == 0 => {
                last_error = Some(error);
                if state.cancellation.load(Ordering::Acquire) {
                    return Err("Core shutdown is in progress".to_string());
                }
                std::thread::sleep(Duration::from_millis(150));
            }
            Err(error) => return Err(error),
        }
    }
    Err(last_error.unwrap_or_else(|| "Desktop login commit did not complete".to_string()))
}

fn parse_desktop_client_id(body: &[u8]) -> Result<String, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid Desktop client identity".to_string())?;
    let client_id = value
        .get("client_id")
        .and_then(serde_json::Value::as_str)
        .ok_or_else(|| "Core Lite omitted the Desktop client identity".to_string())?;
    if !(32..=64).contains(&client_id.len())
        || !client_id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_')
    {
        return Err("Core Lite returned an invalid Desktop client identity".to_string());
    }
    Ok(client_id.to_string())
}

fn parse_owner_initialized(body: &[u8]) -> Result<bool, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid setup status".to_string())?;
    value
        .get("owner_initialized")
        .and_then(serde_json::Value::as_bool)
        .ok_or_else(|| "Core Lite returned an incomplete setup status".to_string())
}

#[cfg(windows)]
struct DesktopInstanceLock {
    handle: usize,
}

#[cfg(windows)]
impl Drop for DesktopInstanceLock {
    fn drop(&mut self) {
        let handle = self.handle as *mut std::ffi::c_void;
        unsafe {
            let _ = ReleaseSemaphore(handle, 1, std::ptr::null_mut());
            let _ = CloseHandle(handle);
        }
    }
}

#[cfg(windows)]
fn acquire_desktop_instance_lock(client_id: &str) -> Result<DesktopInstanceLock, String> {
    let name = format!("Local\\GLAFIRA-Desktop-{client_id}");
    let name: Vec<u16> = name.encode_utf16().chain(std::iter::once(0)).collect();
    let handle = unsafe { CreateSemaphoreW(std::ptr::null(), 1, 1, name.as_ptr()) };
    if handle.is_null() {
        return Err("cannot create the Desktop instance lock".to_string());
    }
    match unsafe { WaitForSingleObject(handle, 0) } {
        WAIT_OBJECT_0 => Ok(DesktopInstanceLock {
            handle: handle as usize,
        }),
        WAIT_TIMEOUT => {
            unsafe {
                let _ = CloseHandle(handle);
            }
            Err("Another GLAFIRA Desktop process is already using this client identity".to_string())
        }
        _ => {
            unsafe {
                let _ = CloseHandle(handle);
            }
            Err("cannot acquire the Desktop instance lock".to_string())
        }
    }
}

#[cfg(not(windows))]
struct DesktopInstanceLock;

#[cfg(not(windows))]
fn acquire_desktop_instance_lock(_client_id: &str) -> Result<DesktopInstanceLock, String> {
    Ok(DesktopInstanceLock)
}

struct ProtectedSessionToken {
    ciphertext: Secret,
    plaintext_len: usize,
}

struct PendingOwnerLogin {
    protected_token: ProtectedSessionToken,
    client_id: String,
    request_id: String,
}

#[cfg(windows)]
fn protect_session_token(token: &Secret) -> Result<ProtectedSessionToken, String> {
    let plaintext_len = token.as_bytes().len();
    if plaintext_len == 0 {
        return Err("Core Lite returned an empty session token".to_string());
    }
    let block_size = CRYPTPROTECTMEMORY_BLOCK_SIZE as usize;
    let padded_len = plaintext_len.div_ceil(block_size) * block_size;
    let mut ciphertext = Secret::new(vec![0; padded_len]);
    ciphertext.as_mut_bytes()[..plaintext_len].copy_from_slice(token.as_bytes());
    let protected = unsafe {
        CryptProtectMemory(
            ciphertext.as_mut_bytes().as_mut_ptr().cast(),
            padded_len as u32,
            CRYPTPROTECTMEMORY_SAME_PROCESS,
        )
    };
    if protected == 0 {
        return Err("cannot protect the Desktop session token in process memory".to_string());
    }
    Ok(ProtectedSessionToken {
        ciphertext,
        plaintext_len,
    })
}

#[cfg(not(windows))]
fn protect_session_token(_token: &Secret) -> Result<ProtectedSessionToken, String> {
    Err("protected Desktop session storage requires Windows".to_string())
}

#[cfg(windows)]
fn unprotect_session_token(token: &ProtectedSessionToken) -> Result<Secret, String> {
    let ciphertext_len = token.ciphertext.as_bytes().len();
    if ciphertext_len == 0
        || ciphertext_len % CRYPTPROTECTMEMORY_BLOCK_SIZE as usize != 0
        || token.plaintext_len == 0
        || token.plaintext_len > ciphertext_len
    {
        return Err("protected Desktop session token is malformed".to_string());
    }
    let mut plaintext = Secret::new(token.ciphertext.as_bytes().to_vec());
    let unprotected = unsafe {
        CryptUnprotectMemory(
            plaintext.as_mut_bytes().as_mut_ptr().cast(),
            ciphertext_len as u32,
            CRYPTPROTECTMEMORY_SAME_PROCESS,
        )
    };
    if unprotected == 0 {
        return Err("cannot unprotect the Desktop session token".to_string());
    }
    Ok(Secret::new(
        plaintext.as_bytes()[..token.plaintext_len].to_vec(),
    ))
}

#[cfg(not(windows))]
fn unprotect_session_token(_token: &ProtectedSessionToken) -> Result<Secret, String> {
    Err("protected Desktop session storage requires Windows".to_string())
}

fn ensure_auth_available(state: &CoreState) -> Result<(), String> {
    if state.cancellation.load(Ordering::Acquire) {
        return Err("GLAFIRA Core is shutting down".to_string());
    }
    if state
        .desktop_instance_lock
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_none()
    {
        return Err(
            "Desktop client identity is not ready or another instance is running".to_string(),
        );
    }
    Ok(())
}

fn ensure_core_ready(state: &CoreState) -> Result<(), String> {
    if state.cancellation.load(Ordering::Acquire) {
        return Err(
            "GLAFIRA Core is shutting down; pending recovery record was retained".to_string(),
        );
    }
    let mut supervisor_guard = state
        .supervisor
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let supervisor = supervisor_guard.as_mut().ok_or_else(|| {
        "Core Lite is not ready; pending recovery record was retained".to_string()
    })?;
    if !supervisor.is_running() || !supervisor.is_ready() {
        return Err("Core Lite is not ready; pending recovery record was retained".to_string());
    }
    let lock_ready = state
        .desktop_instance_lock
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_some();
    if !lock_ready {
        state.ensure_desktop_instance_lock(supervisor)?;
    }
    Ok(())
}

fn cancel_owner_recovery_tracking(state: &CoreState) -> Result<(), String> {
    ensure_core_ready(state)?;
    ensure_auth_available(state)?;
    clear_owner_recovery_id(state)
}

fn append_json_string(target: &mut Secret, value: &str) {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    target.push(b'"');
    for byte in value.as_bytes() {
        match *byte {
            b'"' | b'\\' => {
                target.push(b'\\');
                target.push(*byte);
            }
            0x00..=0x1f => {
                target.extend_from_slice(b"\\u00");
                target.push(HEX[(byte >> 4) as usize]);
                target.push(HEX[(byte & 0x0f) as usize]);
            }
            _ => target.push(*byte),
        }
    }
    target.push(b'"');
}

fn owner_recovery_request_body(
    password: Option<&str>,
    recovery_id: &str,
    attempt_id: Option<&str>,
) -> Secret {
    // Every input byte can expand to six ASCII bytes (for example, a control
    // character encoded as \\u00XX). Reserve the full escaped upper bound
    // before appending any capability or password bytes, so Vec never moves
    // an allocation containing partially written secrets.
    let escaped_capacity = recovery_id
        .len()
        .saturating_mul(6)
        .saturating_add(password.map_or(0, |value| value.len().saturating_mul(6)))
        .saturating_add(attempt_id.map_or(0, |value| value.len().saturating_mul(6)));
    let mut body = Secret::new(Vec::with_capacity(escaped_capacity.saturating_add(64)));
    body.extend_from_slice(b"{\"recovery_id\":");
    append_json_string(&mut body, recovery_id);
    if let Some(password) = password {
        body.extend_from_slice(b",\"password\":");
        append_json_string(&mut body, password);
        if let Some(attempt_id) = attempt_id {
            body.extend_from_slice(b",\"attempt_id\":");
            append_json_string(&mut body, attempt_id);
        }
    }
    body.push(b'}');
    body
}

#[cfg(windows)]
fn protect_recovery_id_for_storage(secret: &Secret) -> Result<Vec<u8>, String> {
    let input = CRYPT_INTEGER_BLOB {
        cbData: u32::try_from(secret.as_bytes().len())
            .map_err(|_| "Recovery identifier is too large".to_string())?,
        pbData: secret.as_bytes().as_ptr() as *mut u8,
    };
    let mut output = CRYPT_INTEGER_BLOB::default();
    let protected = unsafe {
        CryptProtectData(
            &input,
            std::ptr::null(),
            std::ptr::null(),
            std::ptr::null(),
            std::ptr::null(),
            CRYPTPROTECT_UI_FORBIDDEN,
            &mut output,
        )
    };
    if protected == 0 {
        return Err("Windows could not protect the pending recovery identifier".to_string());
    }
    if output.pbData.is_null() || output.cbData == 0 || output.cbData > 4096 {
        if !output.pbData.is_null() {
            unsafe {
                LocalFree(output.pbData.cast());
            }
        }
        return Err("Windows returned an invalid protected recovery record".to_string());
    }
    let bytes =
        unsafe { std::slice::from_raw_parts(output.pbData, output.cbData as usize).to_vec() };
    unsafe {
        LocalFree(output.pbData.cast());
    }
    Ok(bytes)
}

#[cfg(not(windows))]
fn protect_recovery_id_for_storage(_secret: &Secret) -> Result<Vec<u8>, String> {
    Err("Persistent recovery protection is available only on Windows".to_string())
}

#[cfg(windows)]
fn unprotect_recovery_id_from_storage(encrypted: &[u8]) -> Result<Secret, String> {
    let input = CRYPT_INTEGER_BLOB {
        cbData: u32::try_from(encrypted.len())
            .map_err(|_| "Protected recovery record is too large".to_string())?,
        pbData: encrypted.as_ptr() as *mut u8,
    };
    let mut output = CRYPT_INTEGER_BLOB::default();
    let unprotected = unsafe {
        CryptUnprotectData(
            &input,
            std::ptr::null_mut(),
            std::ptr::null(),
            std::ptr::null(),
            std::ptr::null(),
            CRYPTPROTECT_UI_FORBIDDEN,
            &mut output,
        )
    };
    if unprotected == 0 {
        return Err("Windows could not unprotect the pending recovery identifier".to_string());
    }
    if output.pbData.is_null() || output.cbData != 32 {
        if !output.pbData.is_null() {
            unsafe {
                std::ptr::write_bytes(output.pbData, 0, output.cbData as usize);
                LocalFree(output.pbData.cast());
            }
        }
        return Err("Windows returned an invalid unprotected recovery identifier".to_string());
    }
    let mut bytes =
        unsafe { std::slice::from_raw_parts(output.pbData, output.cbData as usize).to_vec() };
    unsafe {
        std::ptr::write_bytes(output.pbData, 0, output.cbData as usize);
        LocalFree(output.pbData.cast());
    }
    if bytes.len() != 32
        || !bytes
            .iter()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        bytes.fill(0);
        return Err("Protected recovery identifier is malformed".to_string());
    }
    Ok(Secret::new(bytes))
}

#[cfg(not(windows))]
fn unprotect_recovery_id_from_storage(_encrypted: &[u8]) -> Result<Secret, String> {
    Err("Persistent recovery protection is available only on Windows".to_string())
}

fn load_pending_owner_recovery_id(state: &CoreState) -> Result<Option<Secret>, String> {
    // Once Core has authoritatively expired this operation, never reload its
    // stale on-disk capability as the ID for a new explicit submission.
    if state.expired_owner_recovery_marker.load(Ordering::Acquire) {
        return Ok(None);
    }
    let mut pending = state
        .pending_owner_recovery_id
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if let Some(protected) = pending.as_ref() {
        return unprotect_session_token(protected).map(Some);
    }
    let path = state
        .pending_owner_recovery_path
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .clone();
    let Some(path) = path else {
        return Ok(None);
    };
    let mut file = match std::fs::File::open(&path) {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(_) => return Err("Could not open the protected pending recovery record".to_string()),
    };
    let metadata = file
        .metadata()
        .map_err(|_| "Could not inspect the protected pending recovery record".to_string())?;
    if metadata.len() > 4096 {
        return Err("Protected pending recovery record exceeds its size limit".to_string());
    }
    let mut encrypted = Vec::with_capacity(metadata.len() as usize);
    std::io::Read::take(&mut file, 4097)
        .read_to_end(&mut encrypted)
        .map_err(|_| "Could not read the protected pending recovery record".to_string())?;
    if encrypted.len() > 4096 {
        encrypted.fill(0);
        return Err("Protected pending recovery record exceeds its size limit".to_string());
    }
    let secret = unprotect_recovery_id_from_storage(&encrypted)?;
    *pending = Some(protect_session_token(&secret)?);
    Ok(Some(secret))
}

#[cfg(windows)]
fn windows_verbatim_path(path: &std::path::Path) -> Result<Vec<u16>, String> {
    use std::os::windows::ffi::OsStrExt;

    if !path.is_absolute() {
        return Err("Pending recovery storage path must be absolute".to_string());
    }
    let mut path: Vec<u16> = path.as_os_str().encode_wide().collect();
    for unit in &mut path {
        if *unit == b'/' as u16 {
            *unit = b'\\' as u16;
        }
    }
    let mut result = Vec::with_capacity(path.len() + 8);
    if path.starts_with(&[b'\\' as u16, b'\\' as u16, b'?' as u16, b'\\' as u16]) {
        result.extend_from_slice(&path);
    } else if path.starts_with(&[b'\\' as u16, b'\\' as u16]) {
        result.extend_from_slice(&[b'\\' as u16, b'\\' as u16, b'?' as u16, b'\\' as u16]);
        result.extend_from_slice(&[b'U' as u16, b'N' as u16, b'C' as u16, b'\\' as u16]);
        result.extend_from_slice(&path[2..]);
    } else if path.len() >= 3
        && ((b'A' as u16..=b'Z' as u16).contains(&path[0])
            || (b'a' as u16..=b'z' as u16).contains(&path[0]))
        && path[1] == b':' as u16
        && path[2] == b'\\' as u16
    {
        result.extend_from_slice(&[b'\\' as u16, b'\\' as u16, b'?' as u16, b'\\' as u16]);
        result.extend_from_slice(&path);
    } else {
        return Err("Pending recovery storage path has an unsupported absolute form".to_string());
    }
    result.push(0);
    Ok(result)
}

#[cfg(windows)]
fn commit_pending_recovery_record(
    temporary: &std::path::Path,
    destination: &std::path::Path,
) -> Result<(), String> {
    use windows_sys::Win32::Storage::FileSystem::{
        MoveFileExW, MOVEFILE_REPLACE_EXISTING, MOVEFILE_WRITE_THROUGH,
    };
    let source = windows_verbatim_path(temporary)?;
    let target = windows_verbatim_path(destination)?;
    let moved = unsafe {
        MoveFileExW(
            source.as_ptr(),
            target.as_ptr(),
            MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,
        )
    };
    if moved == 0 {
        return Err("Could not durably commit the protected pending recovery record".to_string());
    }
    Ok(())
}

#[cfg(not(windows))]
fn commit_pending_recovery_record(
    temporary: &std::path::Path,
    destination: &std::path::Path,
) -> Result<(), String> {
    std::fs::rename(temporary, destination)
        .map_err(|_| "Could not commit the protected pending recovery record".to_string())
}

fn capture_owner_recovery_snapshot(state: &CoreState) {
    // Capture credentials present immediately before the first recovery POST.
    // Protected ciphertext identity is sufficient; plaintext tokens are never
    // decrypted merely to build the recovery snapshot.
    let covered: Vec<Vec<u8>> = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .iter()
        .map(|token| token.ciphertext.as_bytes().to_vec())
        .collect();
    *state
        .pending_owner_recovery_logout_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = Some(covered);
    let active_snapshot = state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .as_ref()
        .map(|token| token.ciphertext.as_bytes().to_vec());
    *state
        .pending_owner_recovery_session_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = active_snapshot;
    // A login whose commit response was lost may already be active in Core.
    // Capture its protected identity too, including when it moved to logout.
    let pending_login_snapshot = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .as_ref()
        .map(|login| login.protected_token.ciphertext.as_bytes().to_vec());
    *state
        .pending_owner_recovery_login_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = pending_login_snapshot;
}

fn get_or_create_owner_recovery_id(state: &CoreState) -> Result<Secret, String> {
    if let Some(secret) = load_pending_owner_recovery_id(state)? {
        return Ok(secret);
    }
    let path = state
        .pending_owner_recovery_path
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .clone();
    let random = generate_random_secret(16)?;
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut recovery_id = Vec::with_capacity(32);
    for byte in random.as_bytes() {
        recovery_id.push(HEX[(byte >> 4) as usize]);
        recovery_id.push(HEX[(byte & 0x0f) as usize]);
    }
    let secret = Secret::new(recovery_id);
    capture_owner_recovery_snapshot(state);
    if let Some(path) = path {
        let parent = path
            .parent()
            .ok_or_else(|| "Pending recovery storage path is invalid".to_string())?;
        std::fs::create_dir_all(parent)
            .map_err(|_| "Could not create protected recovery storage directory".to_string())?;
        let encrypted = protect_recovery_id_for_storage(&secret)?;
        let temporary = path.with_extension("pending");
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create(true)
            .truncate(true)
            .open(&temporary)
            .map_err(|_| "Could not create the protected pending recovery record".to_string())?;
        file.write_all(&encrypted)
            .map_err(|_| "Could not write the protected pending recovery record".to_string())?;
        file.sync_all().map_err(|_| {
            "Could not flush the protected pending recovery record to disk".to_string()
        })?;
        drop(file);
        commit_pending_recovery_record(&temporary, &path)?;
    }
    *state
        .pending_owner_recovery_id
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = Some(protect_session_token(&secret)?);
    // The new protected record is durable before the expired marker is
    // forgotten, so a restart cannot resurrect the previous operation.
    state
        .expired_owner_recovery_marker
        .store(false, Ordering::Release);
    Ok(secret)
}

fn set_owner_recovery_attempt_id(state: &CoreState, attempt_id: &str) -> Result<Secret, String> {
    if attempt_id.len() != 32
        || !attempt_id
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("Owner recovery attempt identifier is malformed".to_string());
    }
    let secret = Secret::new(attempt_id.as_bytes().to_vec());
    let protected = protect_session_token(&secret)?;
    *state
        .pending_owner_recovery_attempt_id
        .lock()
        .unwrap_or_else(|error| error.into_inner()) = Some(protected);
    Ok(secret)
}

fn clear_owner_recovery_id(state: &CoreState) -> Result<(), String> {
    let path = state
        .pending_owner_recovery_path
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .clone();
    if let Some(path) = path {
        match std::fs::remove_file(path) {
            Ok(()) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(_) => {
                return Err("Could not clear the protected pending recovery record".to_string())
            }
        }
    }
    state
        .pending_owner_recovery_id
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .pending_owner_recovery_logout_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .pending_owner_recovery_session_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .pending_owner_recovery_login_snapshot
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .pending_owner_recovery_attempt_id
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
    state
        .expired_owner_recovery_marker
        .store(false, Ordering::Release);
    Ok(())
}

fn clear_rejected_owner_recovery(state: &CoreState) -> Result<(), String> {
    // Reaching the definitive 401 branch means any persisted operation was
    // reconciled above and no earlier unresolved submission remains.
    clear_owner_recovery_id(state)
}

fn clear_owner_session(state: &CoreState) {
    state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take();
}

fn clear_owner_session_if_matches(state: &CoreState, expected_token: &[u8]) {
    let mut current = state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let matches = current
        .as_ref()
        .and_then(|protected| unprotect_session_token(protected).ok())
        .is_some_and(|token| token.as_bytes() == expected_token);
    if matches {
        current.take();
    }
}

#[tauri::command]
async fn owner_setup_status(app: tauri::AppHandle) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let response = core_request(&state, "GET", "/auth/setup/status", None, None, None)?;
        if response.status != 200 {
            return Err(response_error(&response));
        }
        let initialized = parse_owner_initialized(&response.body)?;
        if initialized {
            state
                .setup_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take();
        } else if state
            .setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none()
        {
            return Err("Первичная настройка недоступна".to_string());
        }
        Ok(initialized)
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[tauri::command]
async fn owner_setup(password: String, app: tauri::AppHandle) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let password = Secret::new(password.into_bytes());
        let password_text = password.as_str()?;
        let password_length = password_text.chars().count();
        if !(12..=1024).contains(&password_length) {
            return Err("Пароль должен содержать от 12 до 1024 символов".to_string());
        }
        let body = password_request_body(password_text)?;
        let setup_token_guard = state
            .setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let setup_token = setup_token_guard
            .as_ref()
            .ok_or_else(|| "Первичная настройка уже завершена или недоступна".to_string())?;
        let initial_status = core_request(&state, "GET", "/auth/setup/status", None, None, None)?;
        if initial_status.status != 200 {
            return Err(response_error(&initial_status));
        }
        if parse_owner_initialized(&initial_status.body)? {
            drop(setup_token_guard);
            state
                .setup_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take();
            return Err("Первичная настройка уже завершена. Выполните вход.".to_string());
        }
        let response = match core_request(
            &state,
            "POST",
            "/auth/setup",
            Some(setup_token.as_bytes()),
            None,
            Some(body.as_bytes()),
        ) {
            Ok(response) => response,
            Err(request_error) => {
                // The Core transaction may have committed even if its reply was
                // lost. Reconcile with the authoritative setup status before
                // leaving the one-time token available for a misleading retry.
                let committed = core_request(&state, "GET", "/auth/setup/status", None, None, None)
                    .ok()
                .filter(|status| status.status == 200)
                .and_then(|status| parse_owner_initialized(&status.body).ok())
                .unwrap_or(false);
                if committed {
                    drop(setup_token_guard);
                    state
                        .setup_token
                        .lock()
                        .unwrap_or_else(|error| error.into_inner())
                        .take();
                    return Err(
                        "Core reports that setup is complete, but this request's password was not confirmed. Try logging in with the password you entered; do not assume setup succeeded."
                            .to_string(),
                    );
                }
                return Err(request_error);
            }
        };
        drop(setup_token_guard);
        match response.status {
            201 => {
                state
                    .setup_token
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                Ok(())
            }
            409 => {
                state
                    .setup_token
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                Err(response_error(&response))
            }
            _ => Err(response_error(&response)),
        }
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

const OWNER_LOGIN_OUTCOME_FRESH: &str = "fresh";

fn owner_login_success_outcome() -> String {
    OWNER_LOGIN_OUTCOME_FRESH.to_string()
}

#[derive(Debug, PartialEq, Eq)]
enum OwnerLoginCommitOutcome {
    Fresh,
    RevokePending(String),
    Failed(String),
}

/// Apply the native login state transition using the actual Core commit and
/// cancellation outcomes. Keeping this decision in one function lets tests
/// exercise fresh and ambiguous Core responses without a live Core process.
fn finalize_owner_login_commit(
    state: &CoreState,
    commit_result: Result<(), String>,
    cancellation_result: Option<Result<String, String>>,
    shutting_down: bool,
) -> Result<OwnerLoginCommitOutcome, String> {
    match commit_result {
        Ok(()) => {
            // Core has committed this login. Promote its protected token before
            // best-effort cleanup of an older recovery marker: a filesystem
            // deletion failure must never turn a confirmed login into failure.
            promote_pending_owner_login(state)?;
            // Do not discard an unresolved recovery capability on login. A
            // later status check must still be able to reconcile its receipt.
            Ok(OwnerLoginCommitOutcome::Fresh)
        }
        Err(commit_error) if shutting_down => Ok(OwnerLoginCommitOutcome::Failed(format!(
            "Desktop login outcome is pending shutdown reconciliation ({commit_error})"
        ))),
        Err(commit_error) => match cancellation_result {
            Some(Ok(cancel_state)) if cancel_state == "committed" => {
                queue_pending_owner_login_for_logout(state)?;
                Ok(OwnerLoginCommitOutcome::RevokePending(format!(
                    "Desktop login outcome was ambiguous ({commit_error}); the recovered session must be revoked. Enter the password again."
                )))
            }
            Some(Ok(cancel_state)) if cancel_state == "cancelled" || cancel_state == "not_found" => {
                clear_pending_owner_login(state);
                Ok(OwnerLoginCommitOutcome::Failed(format!(
                    "Desktop login could not be committed ({commit_error}); the pending session was cancelled and existing committed sessions remain active."
                )))
            }
            Some(Ok(cancel_state)) => Ok(OwnerLoginCommitOutcome::Failed(format!(
                "Desktop login commit failed ({commit_error}); Core returned unexpected cancellation state ({cancel_state})."
            ))),
            Some(Err(cancel_error)) => Ok(OwnerLoginCommitOutcome::Failed(format!(
                "Desktop login outcome is unknown ({commit_error}); pending-session reconciliation failed ({cancel_error})."
            ))),
            None => Ok(OwnerLoginCommitOutcome::Failed(format!(
                "Desktop login outcome is unknown ({commit_error}); pending-session reconciliation was not attempted."
            ))),
        },
    }
}

#[tauri::command]
async fn owner_login(password: String, app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        // A pending attempt is never promoted as the result of a new
        // password submission. Reconcile it as cleanup, revoke any committed
        // session it left behind, then require Core to verify this password.
        reconcile_pending_owner_login(&state, false)?;
        revoke_pending_owner_logout_tokens(&state)?;
        let has_active_session = cached_owner_session_status(&state)?;
        ensure_no_active_owner_session(has_active_session)?;
        if !has_active_session {
            clear_owner_session(&state);
        }
        // Core stages a short-lived session without revoking any committed
        // session. Desktop commits it only after DPAPI protection succeeds; the
        // owner session cap is enforced without evicting existing sessions.
        let password = Secret::new(password.into_bytes());
        let password_text = password.as_str()?;
        let password_length = password_text.chars().count();
        if !(12..=1024).contains(&password_length) {
            return Err("Пароль должен содержать от 12 до 1024 символов".to_string());
        }
        let client_identity = core_request(&state, "GET", "/auth/client-id", None, None, None)?;
        if client_identity.status != 200 {
            return Err(login_response_error(&client_identity));
        }
        let client_id = parse_desktop_client_id(&client_identity.body)?;
        let request_id = generate_login_request_id()?;
        let body = login_request_body(password_text, &client_id, &request_id)?;
        // Login is deliberately non-idempotent. If this response is lost, do
        // not replay the password or try to recover a raw bearer token; the
        // uncommitted session expires automatically while existing sessions stay valid.
        let response = core_request(
            &state,
            "POST",
            "/auth/login",
            None,
            None,
            Some(body.as_bytes()),
        )?;
        if response.status != 200 {
            return Err(login_response_error(&response));
        }

        let response_body = Secret::new(response.body);
        let mut payload: serde_json::Value = serde_json::from_slice(response_body.as_bytes())
            .map_err(|_| "Core Lite returned an invalid login response".to_string())?;
        let token_value = payload
            .get_mut("access_token")
            .map(serde_json::Value::take)
            .ok_or_else(|| "Core Lite login response omitted its session token".to_string())?;
        let token = match token_value {
            serde_json::Value::String(token) => Secret::new(token.into_bytes()),
            _ => return Err("Core Lite returned an invalid session token".to_string()),
        };
        if token.as_bytes().len() < 32
            || token.as_bytes().len() > 128
            || !token
                .as_bytes()
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || *byte == b'-' || *byte == b'_')
        {
            return Err("Core Lite returned an invalid session token".to_string());
        }
        let protected_token = match protect_session_token(&token) {
            Ok(protected) => protected,
            Err(error) => {
                return match cancel_pending_login(&state, &token, &client_id, &request_id) {
                    Ok(state) if state == "cancelled" || state == "not_found" => Err(format!(
                        "Desktop could not protect the new token; the pending session was cancelled and existing committed sessions remain active. {error}"
                    )),
                    Ok(state) if state == "committed" => Err(format!(
                        "Core reports that this token was already committed, but Desktop could not protect it. Sign in again; no existing session was evicted. {error}"
                    )),
                    Ok(state) => Err(format!(
                        "Desktop could not protect the token; Core returned an unexpected cancellation state ({state}). {error}"
                    )),
                    Err(cancel_error) => Err(format!(
                        "Desktop could not protect the new token ({error}); Core cancellation could not be confirmed ({cancel_error}). The pending session will expire automatically."
                    )),
                };
            }
        };
        store_pending_owner_login(
            &state,
            PendingOwnerLogin {
                protected_token,
                client_id: client_id.clone(),
                request_id: request_id.clone(),
            },
        )?;
        let commit_result = commit_pending_login(&state, &token, &client_id, &request_id);
        let cancellation_result = if commit_result.is_err()
            && !state.cancellation.load(Ordering::Acquire)
        {
            Some(cancel_pending_login(&state, &token, &client_id, &request_id))
        } else {
            None
        };
        match finalize_owner_login_commit(
            &state,
            commit_result,
            cancellation_result,
            state.cancellation.load(Ordering::Acquire),
        )? {
            OwnerLoginCommitOutcome::Fresh => Ok(owner_login_success_outcome()),
            OwnerLoginCommitOutcome::RevokePending(error) => {
                if let Err(revoke_error) = revoke_pending_owner_logout_tokens(&state) {
                    return Err(format!(
                        "{error} The session remains locked pending revocation retry: {revoke_error}"
                    ));
                }
                Err(error.replace("must be revoked", "was revoked"))
            }
            OwnerLoginCommitOutcome::Failed(error) => Err(error),
        }
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[tauri::command]
async fn owner_recover_sessions(
    password: String,
    attempt_id: String,
    app: tauri::AppHandle,
) -> Result<usize, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        // Password-authenticated recovery is the escape hatch for orphaned or
        // unreadable local session credentials. Do not require local token
        // decryption/revocation before the owner can prove their password.
        let password = Secret::new(password.into_bytes());
        let password_text = password.as_str()?;
        let password_length = password_text.chars().count();
        if !(12..=1024).contains(&password_length) {
            return Err("Пароль должен содержать от 12 до 1024 символов".to_string());
        }
        // Reject malformed caller input before creating or persisting any
        // recovery capability or credential snapshot.
        if attempt_id.len() != 32
            || !attempt_id
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("Owner recovery attempt identifier is malformed".to_string());
        }
        // Reconcile any persisted operation before starting this explicit
        // password submission. A committed receipt belongs to the prior
        // operation: finalize it, retire its ID, then allocate a fresh ID so
        // this submission can revoke sessions created after that receipt.
        let (mut recovery_id, had_pending_operation) = match load_pending_owner_recovery_id(&state)?
        {
            Some(recovery_id) => (recovery_id, true),
            None => (get_or_create_owner_recovery_id(&state)?, false),
        };
        // A newly allocated ID cannot have a receipt yet. Avoid making a
        // status request a prerequisite for the first password submission;
        // only persisted operations need reconciliation before retry.
        let previous_receipt = if had_pending_operation {
            let recovery_id_text = recovery_id.as_str()?;
            let status_body = owner_recovery_request_body(None, recovery_id_text, None);
            let status_response = core_request_with_idempotency_key(
                &state,
                "POST",
                "/auth/sessions/recover/status",
                Some(status_body.as_bytes()),
                recovery_id.as_bytes(),
            )
            .map_err(|error| format!("owner_recovery_outcome_unknown: {error}"))?;
            if status_response.status == 410 {
                clear_expired_owner_recovery(&state)?;
                return Err("owner_recovery_expired".to_string());
            }
            owner_recovery_status_body(status_response)?
        } else {
            None
        };
        if let Some(previous_receipt) = previous_receipt {
            let preserve_newer_active_session = cached_owner_session_status(&state).unwrap_or(true);
            finalize_owner_recovery(
                &state,
                previous_receipt.as_bytes(),
                recovery_id.as_str()?,
                preserve_newer_active_session,
            )?;
            recovery_id = get_or_create_owner_recovery_id(&state)?;
        } else if had_pending_operation {
            // The persisted operation has no receipt yet. Refresh the
            // credential snapshot before its explicit password retry.
            capture_owner_recovery_snapshot(&state);
        }
        let recovery_id_text = recovery_id.as_str()?;
        let attempt_id = set_owner_recovery_attempt_id(&state, &attempt_id)?;
        let attempt_id_text = std::str::from_utf8(attempt_id.as_bytes())
            .map_err(|_| "Protected recovery attempt identifier is malformed".to_string())?;
        let body = owner_recovery_request_body(
            Some(password_text),
            recovery_id_text,
            Some(attempt_id_text),
        );
        let response = match core_request_with_idempotency_key(
            &state,
            "POST",
            "/auth/sessions/recover",
            Some(body.as_bytes()),
            recovery_id.as_bytes(),
        ) {
            Ok(response) => response,
            Err(error) => {
                return Err(format!("owner_recovery_outcome_unknown: {error}"));
            }
        };
        if response.status >= 500 {
            return Err(format!(
                "owner_recovery_outcome_unknown: {}",
                login_response_error(&response)
            ));
        }
        if response.status == 410 {
            clear_expired_owner_recovery(&state)?;
            return Err("owner_recovery_expired".to_string());
        }
        if response.status == 401 {
            clear_rejected_owner_recovery(&state)?;
            return Err(format!(
                "owner_recovery_rejected: {}",
                login_response_error(&response)
            ));
        }
        if response.status != 200 {
            return Err(login_response_error(&response));
        }

        // Only a valid receipt permits finalization. A session that remains
        // active after the receipt belongs to a later login and is preserved.
        let response_body = Secret::new(response.body);
        // A local token may be unreadable even though Core has a valid
        // committed receipt. In that ambiguous case preserve local credentials;
        // never let a cache-read failure block reconciliation of the receipt.
        let preserve_newer_active_session = cached_owner_session_status(&state).unwrap_or(true);
        finalize_owner_recovery(
            &state,
            response_body.as_bytes(),
            &recovery_id_text,
            preserve_newer_active_session,
        )
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}
#[tauri::command]
async fn owner_recovery_status(app: tauri::AppHandle) -> Result<Option<usize>, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let Some(recovery_id) = load_pending_owner_recovery_id(&state)? else {
            return Ok(None);
        };
        let recovery_id = std::str::from_utf8(recovery_id.as_bytes())
            .map_err(|_| "Protected recovery identifier is malformed".to_string())?;
        if recovery_id.len() != 32
            || !recovery_id
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err("Protected recovery identifier is malformed".to_string());
        }
        let body = owner_recovery_request_body(None, recovery_id, None);
        let response = core_request_with_idempotency_key(
            &state,
            "POST",
            "/auth/sessions/recover/status",
            Some(body.as_bytes()),
            recovery_id.as_bytes(),
        )
        .map_err(|error| format!("owner_recovery_outcome_unknown: {error}"))?;
        if response.status == 410 {
            clear_expired_owner_recovery(&state)?;
            return Err("owner_recovery_expired".to_string());
        }
        let response_body = require_owner_recovery_status_receipt(response)?;
        // As above, an unreadable local token is not evidence that no newer
        // session exists. Preserve it while consuming the durable Core receipt.
        let preserve_newer_active_session = cached_owner_session_status(&state).unwrap_or(true);
        finalize_owner_recovery(
            &state,
            response_body.as_bytes(),
            recovery_id,
            preserve_newer_active_session,
        )
        .map(Some)
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[tauri::command]
async fn owner_cancel_recovery(app: tauri::AppHandle) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        // The live Core probe is repeated here; the renderer's last readiness
        // snapshot is not sufficient to delete the only receipt lookup ID.
        cancel_owner_recovery_tracking(&state)
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[tauri::command]
async fn owner_session_status(app: tauri::AppHandle) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;
        let authenticated = cached_owner_session_status(&state)?;
        if !authenticated {
            clear_owner_session(&state);
        }
        Ok(authenticated)
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[tauri::command]
async fn owner_start_device_pairing(app: tauri::AppHandle) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;
        let token = {
            let token_guard = state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(token) = token_guard.as_ref() else {
                return Err("owner_session_required: sign in before pairing a device".to_string());
            };
            unprotect_session_token(token)?
        };
        let mut response = core_request(
            &state,
            "POST",
            "/devices/pairing?require_bridge=true",
            None,
            Some(token.as_bytes()),
            None,
        )?;
        if response.status == 401 {
            clear_owner_session(&state);
            return Err("owner_session_expired: sign in again before pairing a device".to_string());
        }
        if response.status != 201 {
            return Err(session_response_error(&response));
        }
        let parsed = parse_owner_pairing_challenge(&response.body);
        response.body.fill(0);
        parsed
    })
    .await
    .map_err(|_| "Core pairing worker failed".to_string())?
}

#[tauri::command]
async fn owner_cancel_device_pairing(app: tauri::AppHandle) -> Result<usize, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;
        let token = {
            let token_guard = state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(token) = token_guard.as_ref() else {
                return Err("owner_session_required: sign in before cancelling pairing".to_string());
            };
            unprotect_session_token(token)?
        };
        let response = core_request(
            &state,
            "POST",
            "/devices/pairing/cancel",
            None,
            Some(token.as_bytes()),
            None,
        )?;
        if response.status == 401 {
            clear_owner_session(&state);
            return Err(
                "owner_session_expired: sign in again before cancelling pairing".to_string(),
            );
        }
        if response.status != 200 {
            return Err(session_response_error(&response));
        }
        parse_cancelled_pairings(&response.body)
    })
    .await
    .map_err(|_| "Core pairing worker failed".to_string())?
}

fn owner_device_id_path(device_id: &str, suffix: &str) -> Result<String, String> {
    let bytes = device_id.as_bytes();
    if bytes.is_empty()
        || bytes.len() > 80
        || !bytes
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || matches!(*b, b'_' | b'-'))
    {
        return Err("Invalid device identifier".to_string());
    }
    if !matches!(
        suffix,
        "approve"
            | "revoke"
            | "revoke-proof"
            | "grant-step-up"
            | "operations-write"
            | "projects-read"
    ) {
        return Err("Invalid device administration action".to_string());
    }
    Ok(format!("/devices/{device_id}/{suffix}"))
}

fn owner_device_list_path(limit: u32, cursor: Option<&str>) -> Result<String, String> {
    if !(1..=100).contains(&limit) {
        return Err("Invalid device page limit".to_string());
    }
    let mut path = format!("/devices?limit={limit}");
    if let Some(cursor) = cursor {
        if cursor.is_empty()
            || cursor.len() > 512
            || !cursor
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        {
            return Err("Invalid device cursor".to_string());
        }
        path.push_str("&cursor=");
        path.push_str(cursor);
    }
    Ok(path)
}

fn owner_device_admin_request(
    state: &CoreState,
    method: &str,
    path: &str,
    body: Option<&[u8]>,
) -> Result<serde_json::Value, String> {
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    ensure_auth_available(state)?;
    let pending_login = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .is_some();
    ensure_no_pending_owner_login(pending_login)?;
    let pending_revocations = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .len();
    ensure_no_pending_owner_logout_tokens(pending_revocations)?;
    let token = {
        let guard = state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|e| e.into_inner());
        let Some(token) = guard.as_ref() else {
            return Err("owner_session_required: sign in to manage devices".to_string());
        };
        unprotect_session_token(token)?
    };
    let mut response = core_request(state, method, path, None, Some(token.as_bytes()), body)?;
    if response.status == 401 {
        response.body.fill(0);
        clear_owner_session(state);
        return Err("owner_session_expired: sign in again to manage devices".to_string());
    }
    if response.status != 200 {
        return Err(session_response_error(&response));
    }
    let parsed = serde_json::from_slice(&response.body)
        .map_err(|_| "Core Lite returned an invalid device-management response".to_string());
    response.body.fill(0);
    parsed
}

fn device_grant_step_up_action(scope: &str) -> Result<&'static str, String> {
    match scope {
        "device:operations:write" => Ok("device.operations_write"),
        "device:projects:read" => Ok("device.shared_read"),
        _ => Err("Unsupported device permission".to_string()),
    }
}

fn owner_device_set_scope_with_step_up(
    state: &CoreState,
    device_id: &str,
    scope: &str,
    enabled: bool,
    password: String,
) -> Result<serde_json::Value, String> {
    let password = Zeroizing::new(password);
    let action = device_grant_step_up_action(scope)?;
    let proof_path = owner_device_id_path(device_id, "grant-step-up")?;
    #[derive(serde::Serialize)]
    struct GrantStepUpRequest<'a> {
        action: &'a str,
        password: &'a str,
    }
    let password_body = Zeroizing::new(
        serde_json::to_vec(&GrantStepUpRequest {
            action,
            password: password.as_str(),
        })
        .map_err(|_| "Unable to prepare owner step-up request".to_string())?,
    );
    let mut proof_response =
        owner_device_admin_request(state, "POST", &proof_path, Some(password_body.as_slice()))?;
    let proof = match proof_response
        .as_object_mut()
        .and_then(|response| response.remove("proof"))
    {
        Some(serde_json::Value::String(proof)) => Zeroizing::new(proof),
        _ => return Err("Core Lite returned an invalid owner step-up proof".to_string()),
    };
    let response_action = proof_response
        .get("action")
        .and_then(serde_json::Value::as_str);
    if response_action != Some(action) {
        return Err("Core Lite returned a misbound owner step-up proof".to_string());
    }
    let expires_in_seconds = proof_response
        .get("expires_in_seconds")
        .and_then(serde_json::Value::as_u64)
        .unwrap_or_default();
    if !(1..=60).contains(&expires_in_seconds) {
        return Err("Core Lite returned an invalid owner step-up proof lifetime".to_string());
    }
    let suffix = match scope {
        "device:operations:write" => "operations-write",
        "device:projects:read" => "projects-read",
        _ => return Err("Unsupported device permission".to_string()),
    };
    let grant_path = owner_device_id_path(device_id, suffix)?;
    #[derive(serde::Serialize)]
    struct GrantMutationRequest<'a> {
        enabled: bool,
        proof: &'a str,
    }
    let grant_body = Zeroizing::new(
        serde_json::to_vec(&GrantMutationRequest {
            enabled,
            proof: proof.as_str(),
        })
        .map_err(|_| "Unable to prepare device permission request".to_string())?,
    );
    owner_device_admin_request(state, "POST", &grant_path, Some(grant_body.as_slice()))
}

fn owner_device_revoke_with_step_up(
    state: &CoreState,
    device_id: &str,
    password: String,
) -> Result<serde_json::Value, String> {
    let password = Zeroizing::new(password);
    let proof_path = owner_device_id_path(device_id, "revoke-proof")?;
    let password_body = Zeroizing::new(
        serde_json::to_vec(&serde_json::json!({ "password": password.as_str() }))
            .map_err(|_| "Unable to prepare owner step-up request".to_string())?,
    );
    let mut proof_response =
        owner_device_admin_request(state, "POST", &proof_path, Some(password_body.as_slice()))?;
    let proof = match proof_response
        .as_object_mut()
        .and_then(|response| response.remove("proof"))
    {
        Some(serde_json::Value::String(proof)) => Zeroizing::new(proof),
        _ => return Err("Core Lite returned an invalid owner step-up proof".to_string()),
    };
    let expires_in_seconds = proof_response
        .get("expires_in_seconds")
        .and_then(serde_json::Value::as_u64)
        .unwrap_or_default();
    if !(1..=60).contains(&expires_in_seconds) {
        return Err("Core Lite returned an invalid owner step-up proof lifetime".to_string());
    }
    let revoke_path = owner_device_id_path(device_id, "revoke")?;
    let revoke_body = Zeroizing::new(
        serde_json::to_vec(&serde_json::json!({ "proof": proof.as_str() }))
            .map_err(|_| "Unable to prepare device-revocation request".to_string())?,
    );
    owner_device_admin_request(state, "POST", &revoke_path, Some(revoke_body.as_slice()))
}

#[tauri::command]
async fn owner_list_devices(
    app: tauri::AppHandle,
    limit: u32,
    cursor: Option<String>,
) -> Result<serde_json::Value, String> {
    let path = owner_device_list_path(limit, cursor.as_deref())?;
    tauri::async_runtime::spawn_blocking(move || {
        owner_device_admin_request(&app.state::<Arc<CoreState>>(), "GET", &path, None)
    })
    .await
    .map_err(|_| "Core device-list worker failed".to_string())?
}

#[tauri::command]
async fn owner_approve_device(
    app: tauri::AppHandle,
    device_id: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let path = owner_device_id_path(&device_id, "approve")?;
        owner_device_admin_request(&state, "POST", &path, None)
    })
    .await
    .map_err(|_| "Core device-approval worker failed".to_string())?
}

#[tauri::command]
async fn owner_set_device_scope(
    app: tauri::AppHandle,
    device_id: String,
    scope: String,
    enabled: bool,
    password: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        owner_device_set_scope_with_step_up(&state, &device_id, &scope, enabled, password)
    })
    .await
    .map_err(|_| "Core device-permission worker failed".to_string())?
}

#[tauri::command]
async fn owner_revoke_device(
    app: tauri::AppHandle,
    device_id: String,
    password: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        owner_device_revoke_with_step_up(&state, &device_id, password)
    })
    .await
    .map_err(|_| "Core device-revocation worker failed".to_string())?
}

fn owner_task_queue_list_path(limit: u32, offset: u32) -> Result<String, String> {
    if !(1..=100).contains(&limit) || offset > 1000 {
        return Err("Invalid task queue page bounds".to_string());
    }
    Ok(format!(
        "/owner/v1/task-queue?limit={limit}&offset={offset}"
    ))
}

fn owner_task_queue_item_path(task_id: &str, action: &str) -> Result<String, String> {
    let bytes = task_id.as_bytes();
    let valid = !bytes.is_empty()
        && bytes.len() <= 128
        && bytes[0].is_ascii_alphanumeric()
        && bytes
            .iter()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(*byte, b'.' | b'_' | b':' | b'-'));
    if !valid {
        return Err("Invalid task queue identifier".to_string());
    }
    match action {
        "get" => Ok(format!("/owner/v1/task-queue/{task_id}")),
        "events" => Ok(format!("/owner/v1/task-queue/{task_id}/events")),
        "cancel" => Ok(format!("/owner/v1/task-queue/{task_id}/cancel")),
        "retry" => Ok(format!("/owner/v1/task-queue/{task_id}/retry")),
        _ => Err("Unsupported task queue operation".to_string()),
    }
}

fn owner_task_queue_events_path(task_id: &str, limit: u16, offset: u32) -> Result<String, String> {
    if !(1..=100).contains(&limit) || offset > 1000 {
        return Err("Invalid task event pagination".to_string());
    }
    let path = owner_task_queue_item_path(task_id, "events")?;
    Ok(format!("{path}?limit={limit}&offset={offset}"))
}

fn owner_task_queue_status_error(status: u16) -> String {
    match status {
        403 => "task_queue_access_denied: owner access is not available".to_string(),
        404 => "task_not_found: refresh the task queue".to_string(),
        409 => "task_conflict: refresh the task state before retrying".to_string(),
        413 => "task_queue_request_too_large".to_string(),
        429 => "task_queue_busy: retry later".to_string(),
        503 => "task_queue_busy: Core Lite is temporarily unavailable; refresh task state before retrying".to_string(),
        _ => format!("task_queue_request_failed: HTTP {status}"),
    }
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct OwnerTaskQueueItem {
    task_id: String,
    task_type: String,
    status: String,
    attempt_count: u32,
    failure_code: Option<String>,
    created_at: String,
    updated_at: String,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct OwnerTaskQueueListResponse {
    items: Vec<OwnerTaskQueueItem>,
    limit: u32,
    offset: u32,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct OwnerTaskQueueEvent {
    event_id: u64,
    task_id: String,
    from_status: Option<String>,
    to_status: String,
    occurred_at: String,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct OwnerTaskQueueEventsResponse {
    items: Vec<OwnerTaskQueueEvent>,
}

fn owner_task_queue_status_is_valid(status: &str) -> bool {
    matches!(
        status,
        "pending" | "running" | "completed" | "failed" | "cancel_requested" | "cancelled"
    )
}

fn owner_task_queue_timestamp_is_valid(value: &str) -> bool {
    value.len() <= 64 && is_rfc3339_datetime(value)
}

fn validate_owner_task_queue_item(
    item: &OwnerTaskQueueItem,
    expected_task_id: Option<&str>,
) -> Result<(), String> {
    let task_type_valid = {
        let bytes = item.task_type.as_bytes();
        !bytes.is_empty()
            && bytes.len() <= 64
            && bytes[0].is_ascii_lowercase()
            && bytes.iter().all(|byte| {
                byte.is_ascii_lowercase()
                    || byte.is_ascii_digit()
                    || matches!(*byte, b'.' | b'_' | b'-')
            })
    };
    let failure_code_valid = item.failure_code.as_ref().map_or(true, |value| {
        let bytes = value.as_bytes();
        !bytes.is_empty()
            && bytes.len() <= 64
            && (bytes[0].is_ascii_lowercase() || bytes[0].is_ascii_digit())
            && bytes.iter().all(|byte| {
                byte.is_ascii_lowercase()
                    || byte.is_ascii_digit()
                    || matches!(*byte, b'.' | b'_' | b'-')
            })
    });
    if !task_type_valid
        || !owner_task_queue_status_is_valid(&item.status)
        || !owner_task_queue_timestamp_is_valid(&item.created_at)
        || !owner_task_queue_timestamp_is_valid(&item.updated_at)
        || !failure_code_valid
        || item.attempt_count > 100
        || expected_task_id.is_some_and(|expected| item.task_id.as_str() != expected)
        || owner_task_queue_item_path(&item.task_id, "get").is_err()
    {
        return Err("Core Lite returned invalid task queue metadata".to_string());
    }
    Ok(())
}

fn parse_owner_task_queue_item(
    body: &[u8],
    expected_task_id: Option<&str>,
) -> Result<serde_json::Value, String> {
    let item: OwnerTaskQueueItem = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned invalid task queue metadata".to_string())?;
    validate_owner_task_queue_item(&item, expected_task_id)?;
    serde_json::to_value(item).map_err(|_| "Unable to encode task queue metadata".to_string())
}

fn parse_owner_task_queue_list(
    body: &[u8],
    expected_limit: u32,
    expected_offset: u32,
) -> Result<serde_json::Value, String> {
    let response: OwnerTaskQueueListResponse = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid task queue page".to_string())?;
    if response.limit != expected_limit
        || response.offset != expected_offset
        || response.items.len() > expected_limit as usize
    {
        return Err("Core Lite returned invalid task queue pagination".to_string());
    }
    for item in &response.items {
        validate_owner_task_queue_item(item, None)?;
    }
    serde_json::to_value(response).map_err(|_| "Unable to encode task queue page".to_string())
}

fn parse_owner_task_queue_events(
    body: &[u8],
    expected_task_id: &str,
) -> Result<serde_json::Value, String> {
    let response: OwnerTaskQueueEventsResponse = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned invalid task state events".to_string())?;
    if response.items.len() > 100 {
        return Err("Core Lite returned too many task state events".to_string());
    }
    let mut previous_event_id = 0;
    for event in &response.items {
        let from_status_valid = event
            .from_status
            .as_ref()
            .map_or(true, |status| owner_task_queue_status_is_valid(status));
        if event.event_id <= previous_event_id
            || event.task_id.as_str() != expected_task_id
            || !owner_task_queue_status_is_valid(&event.to_status)
            || !from_status_valid
            || !owner_task_queue_timestamp_is_valid(&event.occurred_at)
        {
            return Err("Core Lite returned invalid task state events".to_string());
        }
        previous_event_id = event.event_id;
    }
    serde_json::to_value(response).map_err(|_| "Unable to encode task state events".to_string())
}

fn owner_task_queue_core_request(
    app: &tauri::AppHandle,
    method: &str,
    path: &str,
) -> Result<CoreHttpResponse, String> {
    let state = Arc::clone(app.state::<Arc<CoreState>>().inner());
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    ensure_auth_available(&state)?;
    let has_pending_login = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_some();
    ensure_no_pending_owner_login(has_pending_login)?;
    let pending_revocations = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .len();
    ensure_no_pending_owner_logout_tokens(pending_revocations)?;

    let token = owner_bridge_session_token(&state)
        .map_err(|_| "owner_session_expired: sign in to manage local tasks".to_string())?;
    let context: CoreRequestContext = {
        let mut supervisor = state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let supervisor = supervisor
            .as_mut()
            .ok_or_else(|| "core_unavailable: Core Lite is not ready".to_string())?;
        supervisor.model_request_context()?
    };
    let response = context
        .request_owner_task_queue(token.as_bytes(), method, path)
        .map_err(|error| {
            if error.starts_with("task_outcome_unknown:") {
                error
            } else {
                "core_unavailable: local task queue request failed".to_string()
            }
        })?;
    if response.status == 401 {
        clear_owner_session_if_matches(&state, token.as_bytes());
        return Err("owner_session_expired: sign in again to manage local tasks".to_string());
    }
    if method == "POST" && matches!(response.status, 500 | 502 | 504) {
        return Err("task_outcome_unknown: refresh task state before retrying".to_string());
    }
    if !(200..300).contains(&response.status) {
        return Err(owner_task_queue_status_error(response.status));
    }
    Ok(response)
}

fn owner_shared_read_path(
    domain: &str,
    aggregate_id: Option<&str>,
    page_limit: Option<u32>,
    cursor: Option<&str>,
) -> Result<String, String> {
    if !matches!(domain, "projects" | "tasks") {
        return Err("Unsupported shared-data domain".to_string());
    }
    let mut path = format!("/owner/v1/{domain}");
    if let Some(aggregate_id) = aggregate_id {
        if page_limit.is_some() || cursor.is_some() {
            return Err("Detail reads do not accept pagination arguments".to_string());
        }
        let bytes = aggregate_id.as_bytes();
        let valid = !bytes.is_empty()
            && bytes.len() <= 128
            && bytes[0].is_ascii_alphanumeric()
            && bytes.iter().all(|byte| {
                byte.is_ascii_alphanumeric() || matches!(*byte, b'.' | b'_' | b':' | b'-')
            });
        if !valid {
            return Err("Invalid shared item identifier".to_string());
        }
        path.push('/');
        path.push_str(aggregate_id);
        return Ok(path);
    }

    let limit = page_limit.unwrap_or(50);
    if !(1..=100).contains(&limit) {
        return Err("Invalid shared-data page limit".to_string());
    }
    path.push_str(&format!("?limit={limit}"));
    if let Some(cursor) = cursor {
        if cursor.is_empty()
            || cursor.len() > 512
            || !cursor
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        {
            return Err("Invalid shared-data cursor".to_string());
        }
        // Core Lite cursors are URL-safe opaque tokens; preserve them byte-for-byte.
        path.push_str("&cursor=");
        path.push_str(cursor);
    }
    Ok(path)
}

fn parse_pre_update_gate_response(body: &[u8]) -> Result<(), String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid recovery-gate response".to_string())?;
    let verified = value
        .get("update_allowed")
        .and_then(serde_json::Value::as_bool)
        == Some(true)
        && value.get("verified").and_then(serde_json::Value::as_bool) == Some(true)
        && value.get("status").and_then(serde_json::Value::as_str) == Some("verified")
        && value.get("kind").and_then(serde_json::Value::as_str) == Some("pre_update")
        && value
            .get("integrity_check")
            .and_then(serde_json::Value::as_str)
            == Some("ok")
        && value
            .get("foreign_key_violations")
            .and_then(serde_json::Value::as_u64)
            == Some(0)
        && value
            .get("required_table_count")
            .and_then(serde_json::Value::as_u64)
            .is_some_and(|count| count > 0)
        && value
            .get("schema_version")
            .and_then(serde_json::Value::as_u64)
            .is_some_and(|version| version > 0);
    if verified {
        Ok(())
    } else {
        Err("Core Lite did not verify a restorable pre-update recovery point".to_string())
    }
}

#[tauri::command]
async fn owner_prepare_update(app: tauri::AppHandle) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;
        let token = {
            let token_guard = state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(token) = token_guard.as_ref() else {
                return Err("owner_session_required: sign in before updating GLAFIRA".to_string());
            };
            unprotect_session_token(token)?
        };
        let mut response = core_request(
            &state,
            "POST",
            "/owner/v1/backup/pre-update",
            None,
            Some(token.as_bytes()),
            None,
        )?;
        if response.status == 401 {
            response.body.fill(0);
            clear_owner_session(&state);
            return Err("owner_session_expired: sign in again before updating GLAFIRA".to_string());
        }
        if response.status != 200 {
            response.body.fill(0);
            return Err(
                "pre_update_recovery_gate_failed: Core Lite could not verify a pre-update backup; installation was blocked"
                    .to_string(),
            );
        }
        let result = parse_pre_update_gate_response(&response.body);
        response.body.fill(0);
        result?;
        // The restore drill can take long enough for the owner session to expire.
        // Revalidate after it completes, immediately before authorizing installation.
        if !cached_owner_session_status(&state)? {
            clear_owner_session(&state);
            return Err(
                "owner_session_expired: sign in again before installing the update".to_string(),
            );
        }
        Ok(true)
    })
    .await
    .map_err(|_| "Core Lite recovery-gate worker failed".to_string())?
}

#[tauri::command]
async fn owner_shared_read(
    app: tauri::AppHandle,
    domain: String,
    aggregate_id: Option<String>,
    page_limit: Option<u32>,
    cursor: Option<String>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;

        let path = owner_shared_read_path(
            &domain,
            aggregate_id.as_deref(),
            page_limit,
            cursor.as_deref(),
        )?;
        let token = {
            let token_guard = state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(token) = token_guard.as_ref() else {
                return Err("owner_session_expired: sign in to view shared data".to_string());
            };
            unprotect_session_token(token)?
        };
        let response = core_request(&state, "GET", &path, None, Some(token.as_bytes()), None)?;
        if response.status == 401 {
            clear_owner_session(&state);
            return Err("owner_session_expired: sign in again to view shared data".to_string());
        }
        if response.status != 200 {
            return Err(match response.status {
                403 => "Owner access to shared data is not available".to_string(),
                404 => "Shared item not found".to_string(),
                503 => "Core Lite is temporarily unavailable".to_string(),
                _ => response_error(&response),
            });
        }
        serde_json::from_slice(&response.body)
            .map_err(|_| "Core Lite returned an invalid shared-data response".to_string())
    })
    .await
    .map_err(|_| "Core shared-data worker failed".to_string())?
}

fn owner_memory_path(memory_id: Option<&str>, suffix: &str) -> Result<String, String> {
    let mut path = String::from("/owner/v1/memory");
    if let Some(id) = memory_id {
        let bytes = id.as_bytes();
        if bytes.is_empty()
            || bytes.len() > 64
            || !bytes
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(*byte, b'-' | b'_'))
        {
            return Err("Invalid memory identifier".to_string());
        }
        path.push('/');
        path.push_str(id);
    }
    path.push_str(suffix);
    Ok(path)
}

fn owner_memory_query_path(query: Option<&str>, limit: u32, offset: u32) -> Result<String, String> {
    if !(1..=100).contains(&limit) || offset > 1000 {
        return Err("Invalid memory page bounds".to_string());
    }
    let mut path = format!("/owner/v1/memory?limit={limit}&offset={offset}");
    if let Some(query) = query {
        if query.trim().is_empty() || query.chars().count() > 128 || query.contains('\0') {
            return Err("Invalid memory search query".to_string());
        }
        path.push_str("&query=");
        for byte in query.as_bytes() {
            if byte.is_ascii_alphanumeric() || matches!(*byte, b'-' | b'_' | b'.' | b'~') {
                path.push(*byte as char);
            } else {
                path.push_str(&format!("%{byte:02X}"));
            }
        }
    }
    Ok(path)
}

fn owner_memory_core_request(
    app: &tauri::AppHandle,
    method: &str,
    path: &str,
    body: Option<&[u8]>,
) -> Result<CoreHttpResponse, String> {
    let state = Arc::clone(app.state::<Arc<CoreState>>().inner());
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    ensure_auth_available(&state)?;
    let has_pending_login = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_some();
    ensure_no_pending_owner_login(has_pending_login)?;
    let pending_revocations = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .len();
    ensure_no_pending_owner_logout_tokens(pending_revocations)?;
    let token = owner_bridge_session_token(&state)
        .map_err(|_| "owner_session_expired: sign in to manage memory".to_string())?;
    let response = core_request(&state, method, path, None, Some(token.as_bytes()), body)
        .map_err(|_| "core_unavailable: local memory request failed".to_string())?;
    if response.status == 401 {
        clear_owner_session_if_matches(&state, token.as_bytes());
        return Err("owner_session_expired: sign in again to manage memory".to_string());
    }
    if !(200..300).contains(&response.status) {
        return Err(match response.status {
            403 => "memory_access_denied: owner access is required".to_string(),
            404 => "memory_not_found: refresh the memory list".to_string(),
            409 => "memory_conflict: refresh the memory entry before retrying".to_string(),
            413 => "memory_request_too_large".to_string(),
            422 => "memory_request_invalid: check the entry fields".to_string(),
            429 | 503 => "memory_busy: Core Lite is temporarily unavailable".to_string(),
            _ if method != "GET" && matches!(response.status, 500 | 502 | 504) => {
                "memory_outcome_unknown: refresh memory state before retrying".to_string()
            }
            _ => format!(
                "memory_request_failed: Core Lite returned HTTP {}",
                response.status
            ),
        });
    }
    Ok(response)
}

fn owner_memory_json_request(
    app: &tauri::AppHandle,
    method: &str,
    path: &str,
    body: Option<serde_json::Value>,
) -> Result<serde_json::Value, String> {
    let encoded = body
        .map(|value| {
            serde_json::to_vec(&value).map_err(|_| "Unable to encode memory request".to_string())
        })
        .transpose()?;
    let response = owner_memory_core_request(app, method, path, encoded.as_deref())?;
    if response.body.len() > 1024 * 1024 {
        return Err("Core Lite returned an oversized memory response".to_string());
    }
    serde_json::from_slice(&response.body)
        .map_err(|_| "Core Lite returned an invalid memory response".to_string())
}

#[tauri::command]
async fn owner_memory_list(
    app: tauri::AppHandle,
    query: Option<String>,
    limit: Option<u32>,
    offset: Option<u32>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path =
            owner_memory_query_path(query.as_deref(), limit.unwrap_or(50), offset.unwrap_or(0))?;
        owner_memory_json_request(&app, "GET", &path, None)
    })
    .await
    .map_err(|_| "Core memory list worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_get(
    app: tauri::AppHandle,
    memory_id: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_memory_path(Some(&memory_id), "")?;
        owner_memory_json_request(&app, "GET", &path, None)
    })
    .await
    .map_err(|_| "Core memory detail worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_versions(
    app: tauri::AppHandle,
    memory_id: String,
    limit: Option<u32>,
    offset: Option<u32>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let limit = limit.unwrap_or(100);
        let offset = offset.unwrap_or(0);
        if !(1..=100).contains(&limit) || offset > 1000 {
            return Err("Invalid memory version page bounds".to_string());
        }
        let path = owner_memory_path(
            Some(&memory_id),
            &format!("/versions?limit={limit}&offset={offset}"),
        )?;
        owner_memory_json_request(&app, "GET", &path, None)
    })
    .await
    .map_err(|_| "Core memory versions worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_create(
    app: tauri::AppHandle,
    title: String,
    content: String,
    source_label: Option<String>,
    source_reference: Option<String>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_memory_path(None, "")?;
        let body = serde_json::json!({
            "title": title,
            "content": content,
            "source_label": source_label,
            "source_reference": source_reference
        });
        owner_memory_json_request(&app, "POST", &path, Some(body))
    })
    .await
    .map_err(|_| "Core memory create worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_update(
    app: tauri::AppHandle,
    memory_id: String,
    expected_version: u64,
    title: String,
    content: String,
    source_label: Option<String>,
    source_reference: Option<String>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_memory_path(Some(&memory_id), "")?;
        let body = serde_json::json!({
            "expected_version": expected_version,
            "title": title,
            "content": content,
            "source_label": source_label,
            "source_reference": source_reference
        });
        owner_memory_json_request(&app, "PUT", &path, Some(body))
    })
    .await
    .map_err(|_| "Core memory update worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_delete(
    app: tauri::AppHandle,
    memory_id: String,
    expected_version: u64,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_memory_path(Some(&memory_id), "")?;
        owner_memory_json_request(
            &app,
            "DELETE",
            &path,
            Some(serde_json::json!({"expected_version": expected_version})),
        )
    })
    .await
    .map_err(|_| "Core memory delete worker failed".to_string())?
}

#[tauri::command]
async fn owner_memory_rollback(
    app: tauri::AppHandle,
    memory_id: String,
    expected_version: u64,
    target_version: u64,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_memory_path(Some(&memory_id), "/rollback")?;
        owner_memory_json_request(
            &app,
            "POST",
            &path,
            Some(serde_json::json!({
                "expected_version": expected_version,
                "target_version": target_version
            })),
        )
    })
    .await
    .map_err(|_| "Core memory rollback worker failed".to_string())?
}

#[tauri::command]
async fn owner_task_queue_list(
    app: tauri::AppHandle,
    limit: Option<u32>,
    offset: Option<u32>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let limit = limit.unwrap_or(50);
        let offset = offset.unwrap_or(0);
        let path = owner_task_queue_list_path(limit, offset)?;
        let response = owner_task_queue_core_request(&app, "GET", &path)?;
        parse_owner_task_queue_list(&response.body, limit, offset)
    })
    .await
    .map_err(|_| "Core task queue list worker failed".to_string())?
}

#[tauri::command]
async fn owner_task_queue_get(
    app: tauri::AppHandle,
    task_id: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_task_queue_item_path(&task_id, "get")?;
        let response = owner_task_queue_core_request(&app, "GET", &path)?;
        parse_owner_task_queue_item(&response.body, Some(&task_id))
    })
    .await
    .map_err(|_| "Core task queue detail worker failed".to_string())?
}

#[tauri::command]
async fn owner_task_queue_events(
    app: tauri::AppHandle,
    task_id: String,
    limit: Option<u16>,
    offset: Option<u32>,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path =
            owner_task_queue_events_path(&task_id, limit.unwrap_or(100), offset.unwrap_or(0))?;
        let response = owner_task_queue_core_request(&app, "GET", &path)?;
        parse_owner_task_queue_events(&response.body, &task_id)
    })
    .await
    .map_err(|_| "Core task queue events worker failed".to_string())?
}

#[tauri::command]
async fn owner_task_queue_cancel(
    app: tauri::AppHandle,
    task_id: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_task_queue_item_path(&task_id, "cancel")?;
        let response = owner_task_queue_core_request(&app, "POST", &path)?;
        parse_owner_task_queue_item(&response.body, Some(&task_id))
            .map_err(|_| "task_outcome_unknown: refresh task state before retrying".to_string())
    })
    .await
    .map_err(|_| "Core task queue cancellation worker failed".to_string())?
}

#[tauri::command]
async fn owner_task_queue_retry(
    app: tauri::AppHandle,
    task_id: String,
) -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let path = owner_task_queue_item_path(&task_id, "retry")?;
        let response = owner_task_queue_core_request(&app, "POST", &path)?;
        parse_owner_task_queue_item(&response.body, Some(&task_id))
            .map_err(|_| "task_outcome_unknown: refresh task state before retrying".to_string())
    })
    .await
    .map_err(|_| "Core task queue retry worker failed".to_string())?
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct ModelGenerationMessage {
    role: String,
    content: String,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct ModelGenerationRequest {
    purpose: String,
    messages: Vec<ModelGenerationMessage>,
    #[serde(skip_serializing_if = "Option::is_none")]
    profile: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    max_output_tokens: Option<u16>,
}

impl ModelGenerationRequest {
    fn validate(&self) -> Result<(), String> {
        let purpose_len = self.purpose.chars().count();
        if self.purpose.trim().is_empty()
            || !(1..=64).contains(&purpose_len)
            || self.messages.is_empty()
            || self.messages.len() > 128
            || self.profile.as_ref().is_some_and(|value| {
                let length = value.chars().count();
                value.trim().is_empty() || !(1..=64).contains(&length)
            })
            || self
                .max_output_tokens
                .is_some_and(|value| !(1..=8192).contains(&value))
        {
            return Err(
                "model_request_invalid: Model request is outside the allowed bounds".to_string(),
            );
        }
        let mut content_bytes = 0usize;
        for message in &self.messages {
            if !matches!(message.role.as_str(), "system" | "user" | "assistant")
                || message.content.trim().is_empty()
                || message.content.chars().count() > 64 * 1024
            {
                return Err("model_request_invalid: Model message is invalid".to_string());
            }
            content_bytes = content_bytes
                .saturating_add(message.content.len())
                .saturating_add(message.role.len())
                .saturating_add(4);
            if content_bytes > 1024 * 1024 {
                return Err("model_request_too_large: Model request exceeds 1 MiB".to_string());
            }
        }
        Ok(())
    }
}

impl Drop for ModelGenerationMessage {
    fn drop(&mut self) {
        zeroize::Zeroize::zeroize(&mut self.role);
        zeroize::Zeroize::zeroize(&mut self.content);
    }
}

impl Drop for ModelGenerationRequest {
    fn drop(&mut self) {
        zeroize::Zeroize::zeroize(&mut self.purpose);
        if let Some(profile) = self.profile.as_mut() {
            zeroize::Zeroize::zeroize(profile);
        }
    }
}

#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct ModelGenerationResponse {
    content: String,
    profile: String,
    model_id: String,
    input_tokens: Option<u64>,
    output_tokens: Option<u64>,
    latency_ms: Option<u64>,
}

fn validate_model_generation_request_id(request_id: &str) -> Result<(), String> {
    if request_id.is_empty()
        || request_id.len() > 64
        || !request_id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_'))
    {
        return Err("invalid model-generation request identifier".to_string());
    }
    Ok(())
}

fn model_generation_response_error(status: u16) -> String {
    match status {
        401 => "owner_session_expired: sign in again before model generation".to_string(),
        403 => "model_policy_denied: local model policy denied this request".to_string(),
        413 => "model_request_too_large: model request exceeds the size limit".to_string(),
        429 => "model_busy: local model is already processing a request".to_string(),
        502 => "model_adapter_failure: local model request failed".to_string(),
        503 => "model_unavailable: no local model adapter is available".to_string(),
        504 => "model_timeout: local model request exceeded its deadline".to_string(),
        _ => format!("model_generation_failed: Core Lite returned HTTP {status}"),
    }
}

fn parse_model_generation_response(body: &[u8]) -> Result<ModelGenerationResponse, String> {
    let response: ModelGenerationResponse = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid model-generation response".to_string())?;
    if response.content.trim().is_empty()
        || response.content.len() > 1024 * 1024
        || response.profile.trim().is_empty()
        || response.profile.chars().count() > 64
        || response.model_id.is_empty()
        || response.model_id.chars().count() > 128
    {
        return Err("Core Lite returned an out-of-bounds model-generation response".to_string());
    }
    Ok(response)
}

struct ActiveModelGenerationGuard {
    state: Arc<CoreState>,
    request_id: String,
}

impl Drop for ActiveModelGenerationGuard {
    fn drop(&mut self) {
        let mut active = self
            .state
            .active_model_generation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if active
            .as_ref()
            .is_some_and(|current| current.request_id == self.request_id)
        {
            if let Some(current) = active.as_ref() {
                current.cancelled.store(true, Ordering::Release);
            }
            active.take();
        }
    }
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ModelRouterHealthResponse {
    state: String,
    message: String,
}

#[derive(Debug, Clone, serde::Serialize)]
#[serde(rename_all = "camelCase")]
struct ModelRouterSettingsStatus {
    settings: ModelRouterSettings,
    runtime: ModelRouterHealthResponse,
    config_error: Option<String>,
}

fn parse_model_router_health(body: &[u8]) -> Result<ModelRouterHealthResponse, String> {
    let response: ModelRouterHealthResponse = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned an invalid Model Router health response".to_string())?;
    if !matches!(
        response.state.as_str(),
        "disabled" | "unavailable" | "not_ready" | "ready" | "error"
    ) || response.message.is_empty()
        || response.message.len() > 256
        || response.message.chars().any(char::is_control)
    {
        return Err("Core Lite returned an out-of-bounds Model Router health response".to_string());
    }
    Ok(response)
}

fn model_router_health_for_state(
    state: &CoreState,
    owner_token: &[u8],
) -> Result<ModelRouterHealthResponse, String> {
    let response = owner_core_call(state, owner_token, "GET", "/owner/v1/model/health", None)?;
    parse_model_router_health(&response.body)
}

fn model_router_settings_status(
    app: &tauri::AppHandle,
) -> Result<ModelRouterSettingsStatus, String> {
    let config_dir = app
        .path()
        .app_config_dir()
        .map_err(|_| "Model Router configuration directory is unavailable".to_string())?;
    let (settings, config_error) = match ModelRouterSettings::load(&config_dir) {
        Ok(settings) => (settings, None),
        Err(error) => (ModelRouterSettings::default(), Some(error)),
    };
    let runtime = if settings.enabled {
        ModelRouterHealthResponse {
            state: "not_ready".to_string(),
            message: "Settings are applied. Run an explicit runtime health check before treating the adapter as ready.".to_string(),
        }
    } else {
        ModelRouterHealthResponse {
            state: "disabled".to_string(),
            message: "Local model adapter is disabled.".to_string(),
        }
    };
    Ok(ModelRouterSettingsStatus {
        settings,
        runtime,
        config_error,
    })
}

fn require_model_settings_owner(state: &CoreState) -> Result<Secret, String> {
    ensure_auth_available(state)?;
    let has_pending_login = state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_some();
    ensure_no_pending_owner_login(has_pending_login)?;
    let pending_revocations = state
        .pending_owner_logout_tokens
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .len();
    ensure_no_pending_owner_logout_tokens(pending_revocations)?;
    ensure_bridge_lifecycle_idle(state)?;
    if !cached_owner_session_status(state)? {
        return Err("An authenticated owner session is required".to_string());
    }
    owner_bridge_session_token(state)
}

#[tauri::command]
fn owner_model_settings_get(
    app: tauri::AppHandle,
    state: State<'_, Arc<CoreState>>,
) -> Result<ModelRouterSettingsStatus, String> {
    let state = state.inner();
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let _owner_token = require_model_settings_owner(state)?;
    model_router_settings_status(&app)
}

#[tauri::command]
fn owner_model_health(
    state: State<'_, Arc<CoreState>>,
) -> Result<ModelRouterHealthResponse, String> {
    let state = state.inner();
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let owner_token = require_model_settings_owner(state)?;
    model_router_health_for_state(state, owner_token.as_bytes())
}

#[tauri::command]
async fn owner_model_settings_save(
    app: tauri::AppHandle,
    settings: ModelRouterSettings,
) -> Result<ModelRouterSettingsStatus, String> {
    let state = Arc::clone(app.state::<Arc<CoreState>>().inner());
    tauri::async_runtime::spawn_blocking(move || {
        let config_dir = app
            .path()
            .app_config_dir()
            .map_err(|_| "Model Router configuration directory is unavailable".to_string())?;

        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let _owner_token = require_model_settings_owner(&state)?;
        let model_environment = settings.validate()?;
        let previous_settings = ModelRouterSettings::load(&config_dir).unwrap_or_default();
        let previous_environment = previous_settings.validate().unwrap_or(None);
        let active_generation = state
            .active_model_generation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if active_generation.is_some() {
            return Err("model_busy: stop the active model-generation request before changing settings".to_string());
        }

        let restart_result = {
            let mut supervisor_guard = state
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let supervisor = supervisor_guard
                .as_mut()
                .ok_or_else(|| "Core Lite is not ready".to_string())?;
            supervisor.restart_with_model_environment(model_environment)
        };
        state.refresh_after_supervisor_restart();
        restart_result?;

        if let Err(save_error) = settings.save(&config_dir) {
            let rollback_result = {
                let mut supervisor_guard = state
                    .supervisor
                    .lock()
                    .unwrap_or_else(|error| error.into_inner());
                match supervisor_guard.as_mut() {
                    Some(supervisor) => supervisor.restart_with_model_environment(previous_environment),
                    None => Err("Core Lite supervisor is unavailable".to_string()),
                }
            };
            state.refresh_after_supervisor_restart();
            if rollback_result.is_err() {
                return Err("Model Router settings could not be saved and the previous runtime could not be restored".to_string());
            }
            return Err(save_error);
        }

        model_router_settings_status(&app)
    })
    .await
    .map_err(|_| "Model Router settings worker failed".to_string())?
}

#[tauri::command]
async fn owner_model_generate(
    app: tauri::AppHandle,
    request_id: String,
    request: ModelGenerationRequest,
) -> Result<ModelGenerationResponse, String> {
    validate_model_generation_request_id(&request_id)?;
    let state = Arc::clone(app.state::<Arc<CoreState>>().inner());
    let cancelled = Arc::new(AtomicBool::new(false));
    {
        let mut active = state
            .active_model_generation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        if active.is_some() {
            return Err("model_busy: another model-generation request is active".to_string());
        }
        *active = Some(ActiveModelGeneration {
            request_id: request_id.clone(),
            cancelled: Arc::clone(&cancelled),
        });
    }
    let _active_guard = ActiveModelGenerationGuard {
        state: Arc::clone(&state),
        request_id,
    };

    tauri::async_runtime::spawn_blocking(move || {
        request.validate()?;
        let body = ZeroizingBytes(
            serde_json::to_vec(&request)
                .map_err(|_| "Unable to serialize the model request".to_string())?,
        );
        if body.0.len() > 1024 * 1024 {
            return Err("model_request_too_large: serialized request exceeds 1 MiB".to_string());
        }
        if cancelled.load(Ordering::Acquire) || state.cancellation.load(Ordering::Acquire) {
            return Err("model_generation_cancelled: request was cancelled".to_string());
        }

        let auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        ensure_auth_available(&state)?;
        let has_pending_login = state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some();
        ensure_no_pending_owner_login(has_pending_login)?;
        let pending_revocations = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .len();
        ensure_no_pending_owner_logout_tokens(pending_revocations)?;

        let token = {
            let token_guard = state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let Some(token) = token_guard.as_ref() else {
                return Err("owner_session_expired: sign in before model generation".to_string());
            };
            unprotect_session_token(token)?
        };
        let context: CoreRequestContext = {
            let mut supervisor = state
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let supervisor = supervisor
                .as_mut()
                .ok_or_else(|| "Core Lite is not ready".to_string())?;
            supervisor.model_request_context()?
        };
        if cancelled.load(Ordering::Acquire) || state.cancellation.load(Ordering::Acquire) {
            return Err("model_generation_cancelled: request was cancelled".to_string());
        }
        drop(auth_operation);

        let response = context.request_model_generation(token.as_bytes(), &body.0, &cancelled)?;
        let status = response.status;
        let response_body = ZeroizingBytes(response.body);
        if cancelled.load(Ordering::Acquire) {
            return Err("model_generation_cancelled: request was cancelled".to_string());
        }
        if status == 401 {
            clear_owner_session_if_matches(&state, token.as_bytes());
            return Err(model_generation_response_error(status));
        }
        if status != 200 {
            return Err(model_generation_response_error(status));
        }
        parse_model_generation_response(&response_body.0)
    })
    .await
    .map_err(|_| "Core model-generation worker failed".to_string())?
}

#[tauri::command]
async fn owner_cancel_model_generation(
    app: tauri::AppHandle,
    request_id: String,
) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || {
        validate_model_generation_request_id(&request_id)?;
        let state = app.state::<Arc<CoreState>>();
        Ok(cancel_active_model_generation(&state, Some(&request_id)))
    })
    .await
    .map_err(|_| "Core model-cancellation worker failed".to_string())?
}

#[tauri::command]
async fn owner_logout(app: tauri::AppHandle) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Arc<CoreState>>();
        let _auth_operation = state
            .auth_operation
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        // Serialize logout with generation startup, then cancel every request
        // registered before this auth operation and revoke the session.
        cancel_active_model_generation(&state, None);
        ensure_auth_available(&state)?;
        reconcile_pending_owner_login(&state, false)?;
        // Move the current session into the retry queue without replacing it
        // with a recovered pending-login token. Logout must revoke both.
        if let Some(active_token) = state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .take()
        {
            state
                .pending_owner_logout_tokens
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .push(active_token);
        }
        revoke_pending_owner_logout_tokens(&state)
    })
    .await
    .map_err(|_| "Core authentication worker failed".to_string())?
}

#[derive(serde::Serialize)]
struct BridgeTlsStageRequest<'a> {
    bind_host: &'a str,
    bind_port: u16,
    certificate_pem: &'a str,
    private_key_pem: &'a str,
}

/// Owns transient PEM and serialized request bytes and clears them on every exit path.
struct ZeroizingBytes(Vec<u8>);

impl Drop for ZeroizingBytes {
    fn drop(&mut self) {
        zeroize::Zeroize::zeroize(&mut self.0);
    }
}

#[derive(serde::Serialize)]
struct BridgeTlsGenerationRequest<'a> {
    generation: &'a str,
    bind_host: &'a str,
    bind_port: u16,
}

fn owner_core_call(
    state: &CoreState,
    owner_token: &[u8],
    method: &str,
    path: &str,
    body: Option<&[u8]>,
) -> Result<CoreHttpResponse, String> {
    let response = core_request(state, method, path, None, Some(owner_token), body)?;
    if !(200..300).contains(&response.status) {
        return Err(response_error(&response));
    }
    Ok(response)
}

struct BridgeTlsStatus {
    active_generation: Option<String>,
    listener_ready: bool,
    configuration_error: Option<String>,
    certificate_sha256: Option<String>,
    not_valid_before: Option<String>,
    not_valid_after: Option<String>,
}

fn optional_status_string(value: &serde_json::Value, name: &str) -> Result<Option<String>, String> {
    match value.get(name) {
        None | Some(serde_json::Value::Null) => Ok(None),
        Some(serde_json::Value::String(text)) if !text.is_empty() && text.len() <= 64 => {
            Ok(Some(text.clone()))
        }
        _ => Err("Core Lite returned invalid Bridge TLS certificate metadata".to_string()),
    }
}

fn parse_utc_certificate_timestamp(value: &str) -> Option<(u32, u32, u32, u32, u32, u32, u32)> {
    if !value.is_ascii() || !value.ends_with("+00:00") {
        return None;
    }
    let core = &value[..value.len().checked_sub(6)?];
    let bytes = core.as_bytes();
    if bytes.len() < 19
        || bytes.get(4) != Some(&b'-')
        || bytes.get(7) != Some(&b'-')
        || bytes.get(10) != Some(&b'T')
        || bytes.get(13) != Some(&b':')
        || bytes.get(16) != Some(&b':')
    {
        return None;
    }
    let digits = |start: usize, end: usize| -> Option<u32> {
        let slice = bytes.get(start..end)?;
        if !slice.iter().all(u8::is_ascii_digit) {
            return None;
        }
        std::str::from_utf8(slice).ok()?.parse().ok()
    };
    let year = digits(0, 4)?;
    let month = digits(5, 7)?;
    let day = digits(8, 10)?;
    let hour = digits(11, 13)?;
    let minute = digits(14, 16)?;
    let second = digits(17, 19)?;
    if year == 0 || !(1..=12).contains(&month) || hour > 23 || minute > 59 || second > 59 {
        return None;
    }
    let leap_year = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    let days_in_month = match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if leap_year => 29,
        2 => 28,
        _ => return None,
    };
    if day == 0 || day > days_in_month {
        return None;
    }
    let nanos = if bytes.len() == 19 {
        0
    } else {
        if bytes.get(19) != Some(&b'.') {
            return None;
        }
        let fraction = bytes.get(20..)?;
        if fraction.is_empty() || fraction.len() > 9 || !fraction.iter().all(u8::is_ascii_digit) {
            return None;
        }
        let parsed: u32 = std::str::from_utf8(fraction).ok()?.parse().ok()?;
        parsed * 10_u32.pow((9 - fraction.len()) as u32)
    };
    Some((year, month, day, hour, minute, second, nanos))
}

fn parse_bridge_tls_status(body: &[u8]) -> Result<BridgeTlsStatus, String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned invalid Bridge TLS status".to_string())?;
    let enabled = value
        .get("enabled")
        .and_then(serde_json::Value::as_bool)
        .ok_or_else(|| "Core Lite returned invalid Bridge TLS status".to_string())?;
    let active_generation = value
        .get("active_generation")
        .and_then(serde_json::Value::as_str)
        .map(str::to_string);
    let listener_ready = value
        .get("listener_ready")
        .and_then(serde_json::Value::as_bool)
        .ok_or_else(|| "Core Lite returned incomplete Bridge TLS status".to_string())?;
    let configuration_error = match value.get("configuration_error") {
        None | Some(serde_json::Value::Null) => None,
        Some(serde_json::Value::String(message)) if !message.is_empty() => {
            Some(bounded_diagnostic(message))
        }
        _ => return Err("Core Lite returned invalid Bridge TLS status".to_string()),
    };
    if enabled != active_generation.is_some() {
        return Err("Core Lite returned inconsistent Bridge TLS status".to_string());
    }
    let certificate_sha256 = optional_status_string(&value, "certificate_sha256")?;
    let not_valid_before = optional_status_string(&value, "not_valid_before")?;
    let not_valid_after = optional_status_string(&value, "not_valid_after")?;
    match (
        enabled,
        certificate_sha256.as_deref(),
        not_valid_before.as_deref(),
        not_valid_after.as_deref(),
    ) {
        (false, None, None, None) => {}
        (true, Some(fingerprint), Some(not_before), Some(not_after)) => {
            if fingerprint.len() != 64
                || !fingerprint
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
            {
                return Err(
                    "Core Lite returned an invalid Bridge certificate fingerprint".to_string(),
                );
            }
            let start = parse_utc_certificate_timestamp(not_before).ok_or_else(|| {
                "Core Lite returned an invalid Bridge certificate start time".to_string()
            })?;
            let end = parse_utc_certificate_timestamp(not_after).ok_or_else(|| {
                "Core Lite returned an invalid Bridge certificate expiry time".to_string()
            })?;
            if start > end {
                return Err(
                    "Core Lite returned inconsistent Bridge certificate validity".to_string(),
                );
            }
        }
        _ => {
            return Err(
                "Core Lite returned incomplete or inconsistent Bridge certificate metadata"
                    .to_string(),
            )
        }
    }
    Ok(BridgeTlsStatus {
        active_generation,
        listener_ready,
        configuration_error,
        certificate_sha256,
        not_valid_before,
        not_valid_after,
    })
}

fn bridge_status_payload(
    status: &BridgeTlsStatus,
    environment: Option<&BridgeEnvironment>,
    supervisor_ready: bool,
) -> Result<serde_json::Value, String> {
    let environment_generation = environment.and_then(BridgeEnvironment::generation);
    if status.active_generation != environment_generation {
        return Err(
            "Core Lite Bridge generation and Desktop listener configuration disagree".to_string(),
        );
    }
    let enabled = status.active_generation.is_some();
    if enabled != status.certificate_sha256.is_some()
        || enabled != status.not_valid_before.is_some()
        || enabled != status.not_valid_after.is_some()
    {
        return Err(
            "Core Lite returned incomplete or inconsistent Bridge certificate metadata".to_string(),
        );
    }
    if !enabled && (status.listener_ready || supervisor_ready) {
        return Err("Disabled Bridge reported an active listener".to_string());
    }
    let listener_ready = enabled && status.listener_ready && supervisor_ready;
    let state = if !enabled {
        "disabled"
    } else if status.configuration_error.is_some() || status.listener_ready != supervisor_ready {
        "degraded"
    } else if listener_ready {
        "ready"
    } else {
        "configured_not_ready"
    };
    let (bind_host, bind_port) = match environment {
        Some(environment) => {
            let port = environment
                .port()
                .parse::<u16>()
                .ok()
                .filter(|port| *port > 0)
                .ok_or_else(|| "Desktop Bridge listener port is invalid".to_string())?;
            (Some(environment.host().to_string()), Some(port))
        }
        None => (None, None),
    };
    Ok(serde_json::json!({
        "state": state,
        "enabled": enabled,
        "listener_ready": listener_ready,
        "bind_host": bind_host,
        "bind_port": bind_port,
        "active_generation": status.active_generation,
        "configuration_error": status.configuration_error,
        "certificate_sha256": status.certificate_sha256,
        "not_valid_before": status.not_valid_before,
        "not_valid_after": status.not_valid_after
    }))
}

fn parse_staged_bridge_tls(
    body: &[u8],
    data_dir: &std::path::Path,
    expected_host: &str,
    expected_port: u16,
) -> Result<(String, PathBuf, PathBuf, String), String> {
    let value: serde_json::Value = serde_json::from_slice(body)
        .map_err(|_| "Core Lite returned invalid staged Bridge TLS metadata".to_string())?;
    let string_field = |name: &str| {
        value
            .get(name)
            .and_then(serde_json::Value::as_str)
            .filter(|value| !value.is_empty())
            .ok_or_else(|| "Core Lite returned incomplete staged Bridge TLS metadata".to_string())
    };
    let generation = string_field("generation")?.to_string();
    if generation.len() != 32
        || !generation
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("Core Lite returned an invalid Bridge TLS generation".to_string());
    }
    if string_field("bind_host")? != expected_host
        || value.get("bind_port").and_then(serde_json::Value::as_u64)
            != Some(u64::from(expected_port))
    {
        return Err("Core Lite staged a different Bridge endpoint than requested".to_string());
    }
    let fingerprint = string_field("certificate_sha256")?.to_string();
    if fingerprint.len() != 64
        || !fingerprint
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("Core Lite returned an invalid Bridge certificate fingerprint".to_string());
    }
    let certificate_path = PathBuf::from(string_field("certificate_path")?);
    let private_key_path = PathBuf::from(string_field("private_key_path")?);
    let generation_dir = data_dir.join("bridge-tls").join(&generation);
    if certificate_path != generation_dir.join("certificate.pem")
        || private_key_path != generation_dir.join("private-key.pem")
    {
        return Err(
            "Core Lite returned Bridge TLS paths outside its managed generation".to_string(),
        );
    }
    Ok((generation, certificate_path, private_key_path, fingerprint))
}

fn owner_bridge_session_token(state: &CoreState) -> Result<Secret, String> {
    let protected = state
        .protected_owner_session_token
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let protected = protected
        .as_ref()
        .ok_or_else(|| "An authenticated owner session is required".to_string())?;
    unprotect_session_token(protected)
}

fn ensure_bridge_lifecycle_idle(state: &CoreState) -> Result<(), String> {
    if state
        .pending_owner_login
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .is_some()
        || state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        || state
            .pending_owner_recovery_attempt_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        || state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        || state
            .pending_owner_recovery_login_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        || state
            .pending_owner_recovery_logout_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some()
        || !state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_empty()
    {
        return Err(
            "Resolve pending owner authentication or recovery work before changing Bridge TLS"
                .to_string(),
        );
    }
    Ok(())
}

fn restart_and_refresh_with_rollback<T: Clone>(
    previous_environment: T,
    next_environment: T,
    mut restart: impl FnMut(T) -> Result<(), String>,
    mut refresh: impl FnMut() -> Result<(), String>,
) -> Result<(), String> {
    restart(next_environment)?;
    if let Err(refresh_error) = refresh() {
        let rollback_result = restart(previous_environment);
        let rollback_refresh_result = refresh();
        return match (rollback_result, rollback_refresh_result) {
            (Ok(()), Ok(())) => Err(format!(
                "Core restart completed but Desktop state refresh failed; previous Bridge configuration was restored: {refresh_error}"
            )),
            (Err(rollback_error), Ok(())) => Err(format!(
                "Core restart completed but Desktop state refresh failed; restoring the previous Bridge configuration also failed: {rollback_error}. Current state must be treated as uncertain and both certificate generations retained."
            )),
            (Ok(()), Err(rollback_refresh_error)) => Err(format!(
                "Core restart completed but Desktop state refresh failed; previous Bridge configuration restarted, but its Desktop state refresh also failed: {refresh_error}; {rollback_refresh_error}"
            )),
            (Err(rollback_error), Err(rollback_refresh_error)) => Err(format!(
                "Core restart and Desktop state refresh failed; restoring the previous Bridge configuration also failed: {rollback_error}; rollback state refresh: {rollback_refresh_error}. Current state must be treated as uncertain and both certificate generations retained."
            )),
        };
    }
    Ok(())
}

fn restart_core_for_bridge(
    state: &CoreState,
    bridge_environment: Option<BridgeEnvironment>,
) -> Result<(), String> {
    let previous_environment = {
        let supervisor_guard = state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        supervisor_guard
            .as_ref()
            .ok_or_else(|| "Core Lite supervisor is unavailable".to_string())?
            .bridge_environment()
    };
    restart_and_refresh_with_rollback(
        previous_environment,
        bridge_environment,
        |environment| {
            let mut supervisor_guard = state
                .supervisor
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            let supervisor = supervisor_guard
                .as_mut()
                .ok_or_else(|| "Core Lite supervisor is unavailable".to_string())?;
            supervisor.restart_with_bridge_environment(environment)
        },
        || state.refresh_after_supervisor_restart(),
    )
}

fn should_retire_staged_generation(
    previous_environment_restored: bool,
    owner_session_valid: bool,
) -> bool {
    previous_environment_restored && owner_session_valid
}

fn bridge_environment_is_restored(
    state: &CoreState,
    expected_environment: &Option<BridgeEnvironment>,
) -> bool {
    let mut supervisor_guard = state
        .supervisor
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let Some(supervisor) = supervisor_guard.as_mut() else {
        return false;
    };
    supervisor.bridge_environment().as_ref() == expected_environment.as_ref()
        && supervisor.is_ready()
}

#[tauri::command]
fn owner_bridge_tls_status(state: State<'_, Arc<CoreState>>) -> Result<serde_json::Value, String> {
    let state = state.inner();
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    ensure_bridge_lifecycle_idle(state)?;
    let owner_token = owner_bridge_session_token(state)?;
    if !cached_owner_session_status(state)? {
        return Err("Owner session is invalid or expired".to_string());
    }

    let response = owner_core_call(
        state,
        owner_token.as_bytes(),
        "GET",
        "/bridge/tls/status",
        None,
    )?;
    let status = parse_bridge_tls_status(&response.body)?;
    let (environment, supervisor_ready) = {
        let mut supervisor_guard = state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let supervisor = supervisor_guard
            .as_mut()
            .ok_or_else(|| "Core Lite supervisor is unavailable".to_string())?;
        let environment = supervisor.bridge_environment();
        let bridge_ready = if environment.is_some() {
            supervisor.is_bridge_ready()
        } else {
            false
        };
        (environment, bridge_ready)
    };
    bridge_status_payload(&status, environment.as_ref(), supervisor_ready)
}

fn selected_bridge_tls_paths(
    certificate: Option<PathBuf>,
    private_key: Option<PathBuf>,
) -> Option<(PathBuf, PathBuf)> {
    Some((certificate?, private_key?))
}

#[cfg(windows)]
fn read_bridge_tls_file(
    path: &std::path::Path,
    maximum_bytes: usize,
) -> Result<ZeroizingBytes, String> {
    use std::os::windows::fs::{MetadataExt, OpenOptionsExt};

    const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
    const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0000_0400;

    if !path.is_absolute() {
        return Err("Bridge TLS input must be an absolute regular file".to_string());
    }
    for component in path.ancestors() {
        let metadata = std::fs::symlink_metadata(component)
            .map_err(|_| "Unable to inspect Bridge TLS input file".to_string())?;
        if metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err("Bridge TLS input cannot use a symbolic link or reparse point".to_string());
        }
    }

    let file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)
        .map_err(|_| "Unable to open Bridge TLS input file".to_string())?;
    let metadata = file
        .metadata()
        .map_err(|_| "Unable to inspect Bridge TLS input file".to_string())?;
    if !metadata.is_file() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
        return Err("Bridge TLS input must be a regular file, not a link or directory".to_string());
    }
    if metadata.len() == 0 || metadata.len() > maximum_bytes as u64 {
        return Err("Bridge TLS input file is empty or exceeds the size limit".to_string());
    }

    let mut bytes = ZeroizingBytes(Vec::with_capacity(metadata.len() as usize));
    let mut bounded = file.take(maximum_bytes as u64 + 1);
    bounded
        .read_to_end(&mut bytes.0)
        .map_err(|_| "Unable to read Bridge TLS input file".to_string())?;
    if bytes.0.is_empty() || bytes.0.len() > maximum_bytes {
        return Err("Bridge TLS input file is empty or exceeds the size limit".to_string());
    }
    std::str::from_utf8(&bytes.0)
        .map_err(|_| "Bridge TLS input file must contain UTF-8 PEM text".to_string())?;
    Ok(bytes)
}

#[cfg(not(windows))]
fn read_bridge_tls_file(
    _path: &std::path::Path,
    _maximum_bytes: usize,
) -> Result<ZeroizingBytes, String> {
    Err("Native Bridge TLS file import is supported only on Windows".to_string())
}

#[tauri::command]
fn owner_bridge_tls_rotate(
    state: State<'_, Arc<CoreState>>,
    bind_host: String,
    bind_port: u16,
) -> Result<serde_json::Value, String> {
    #[cfg(windows)]
    {
        {
            let native_state = state.inner().as_ref();
            let _auth_operation = native_state
                .auth_operation
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            ensure_bridge_lifecycle_idle(native_state)?;
            let _owner_token = owner_bridge_session_token(native_state)?;
            if !cached_owner_session_status(native_state)? {
                return Err("Owner session is invalid or expired".to_string());
            }
        }
    }

    #[cfg(not(windows))]
    {
        let _ = (state, bind_host, bind_port);
        return Err("Native Bridge TLS file import is supported only on Windows".to_string());
    }

    #[cfg(windows)]
    {
        const MAX_CERTIFICATE_PEM_BYTES: usize = 8 * 1024;
        const MAX_PRIVATE_KEY_PEM_BYTES: usize = 4 * 1024;

        let Some(certificate) = rfd::FileDialog::new()
            .set_title("Select Bridge TLS certificate")
            .add_filter("PEM certificate", &["pem", "crt"])
            .pick_file()
        else {
            return Ok(serde_json::json!({ "cancelled": true }));
        };
        let Some(private_key) = rfd::FileDialog::new()
            .set_title("Select Bridge TLS private key")
            .add_filter("PEM private key", &["pem", "key"])
            .pick_file()
        else {
            return Ok(serde_json::json!({ "cancelled": true }));
        };
        let (certificate_path, private_key_path) =
            selected_bridge_tls_paths(Some(certificate), Some(private_key))
                .ok_or_else(|| "Both Bridge TLS files must be selected".to_string())?;

        let certificate_bytes = read_bridge_tls_file(&certificate_path, MAX_CERTIFICATE_PEM_BYTES)?;
        let private_key_bytes = read_bridge_tls_file(&private_key_path, MAX_PRIVATE_KEY_PEM_BYTES)?;
        owner_bridge_tls_rotate_with_material(
            state.inner().as_ref(),
            bind_host,
            bind_port,
            certificate_bytes,
            private_key_bytes,
        )
    }
}

fn owner_bridge_tls_rotate_with_material(
    state: &CoreState,
    bind_host: String,
    bind_port: u16,
    certificate_bytes: ZeroizingBytes,
    private_key_bytes: ZeroizingBytes,
) -> Result<serde_json::Value, String> {
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    ensure_bridge_lifecycle_idle(state)?;
    let owner_token = owner_bridge_session_token(state)?;
    if !cached_owner_session_status(state)? {
        return Err("Owner session is invalid or expired".to_string());
    }

    let status = owner_core_call(
        state,
        owner_token.as_bytes(),
        "GET",
        "/bridge/tls/status",
        None,
    )?;
    let previous_status = parse_bridge_tls_status(&status.body)?;
    let previous_generation = previous_status.active_generation;
    let (previous_environment, data_dir) = {
        let supervisor_guard = state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let supervisor = supervisor_guard
            .as_ref()
            .ok_or_else(|| "Core Lite supervisor is unavailable".to_string())?;
        (
            supervisor.bridge_environment(),
            supervisor.data_dir().to_path_buf(),
        )
    };
    if previous_environment
        .as_ref()
        .and_then(BridgeEnvironment::generation)
        .as_deref()
        != previous_generation.as_deref()
    {
        return Err(
            "Stored Bridge TLS generation and Desktop listener configuration disagree".to_string(),
        );
    }
    if let Some(previous) = previous_environment.as_ref() {
        if previous.host() != bind_host || previous.port().parse::<u16>().ok() != Some(bind_port) {
            return Err(
                "Bridge certificate rotation must retain the existing bind host and port"
                    .to_string(),
            );
        }
    }

    let stage_body = {
        let certificate_text = std::str::from_utf8(&certificate_bytes.0)
            .map_err(|_| "Bridge certificate PEM must be UTF-8".to_string())?;
        let private_key_text = std::str::from_utf8(&private_key_bytes.0)
            .map_err(|_| "Bridge private-key PEM must be UTF-8".to_string())?;
        ZeroizingBytes(
            serde_json::to_vec(&BridgeTlsStageRequest {
                bind_host: &bind_host,
                bind_port,
                certificate_pem: certificate_text,
                private_key_pem: private_key_text,
            })
            .map_err(|_| "Unable to prepare Bridge TLS staging request".to_string())?,
        )
    };
    let stage_response = owner_core_call(
        state,
        owner_token.as_bytes(),
        "POST",
        "/bridge/tls/stage",
        Some(&stage_body.0),
    )?;
    drop(stage_body);
    drop(certificate_bytes);
    drop(private_key_bytes);
    let (generation, certificate_path, private_key_path, fingerprint) =
        parse_staged_bridge_tls(&stage_response.body, &data_dir, &bind_host, bind_port)?;
    let next_environment = BridgeEnvironment::from_values(
        &bind_host,
        bind_port,
        &certificate_path,
        &private_key_path,
    )?;

    if let Err(restart_error) = restart_core_for_bridge(state, Some(next_environment)) {
        if should_retire_staged_generation(
            bridge_environment_is_restored(state, &previous_environment),
            cached_owner_session_status(state).unwrap_or(false),
        ) {
            let retire_body = serde_json::to_vec(&BridgeTlsRetireRequest {
                generation: &generation,
            })
            .unwrap_or_default();
            let _ = owner_core_call(
                state,
                owner_token.as_bytes(),
                "POST",
                "/bridge/tls/retire",
                Some(&retire_body),
            );
        }
        return Err(restart_error);
    }

    let activation_body = serde_json::to_vec(&BridgeTlsGenerationRequest {
        generation: &generation,
        bind_host: &bind_host,
        bind_port,
    })
    .map_err(|_| "Unable to prepare Bridge TLS activation request".to_string())?;
    let activation = owner_core_call(
        state,
        owner_token.as_bytes(),
        "POST",
        "/bridge/tls/activate",
        Some(&activation_body),
    );
    if let Err(activation_error) = activation {
        let active_now = owner_core_call(
            state,
            owner_token.as_bytes(),
            "GET",
            "/bridge/tls/status",
            None,
        )
        .and_then(|response| parse_bridge_tls_status(&response.body));
        match active_now {
            Ok(status)
                if status.active_generation.as_deref() == Some(generation.as_str())
                    && status.listener_ready => {}
            Ok(status) if status.active_generation == previous_generation => {
                restart_core_for_bridge(state, previous_environment.clone())?;
                let retire_body = serde_json::to_vec(&BridgeTlsRetireRequest {
                    generation: &generation,
                })
                .unwrap_or_default();
                let _ = owner_core_call(
                    state,
                    owner_token.as_bytes(),
                    "POST",
                    "/bridge/tls/retire",
                    Some(&retire_body),
                );
                return Err(activation_error);
            }
            Ok(_) => {
                return Err(format!(
                    "Bridge TLS activation outcome is inconsistent; the new Core remains running and both generations are retained: {activation_error}"
                ));
            }
            Err(status_error) => {
                return Err(format!(
                    "Bridge TLS activation outcome is unknown; the new Core remains running and both generations are retained: {activation_error}; status: {status_error}"
                ));
            }
        }
    }

    let retired_previous = if let Some(previous) = previous_generation.as_deref() {
        let retire_body = serde_json::to_vec(&BridgeTlsRetireRequest {
            generation: previous,
        })
        .map_err(|_| "Unable to prepare previous Bridge TLS retirement request".to_string())?;
        owner_core_call(
            state,
            owner_token.as_bytes(),
            "POST",
            "/bridge/tls/retire",
            Some(&retire_body),
        )
        .is_ok()
    } else {
        true
    };
    Ok(serde_json::json!({
        "enabled": true,
        "generation": generation,
        "certificate_sha256": fingerprint,
        "previous_generation_retired": retired_previous
    }))
}

#[derive(serde::Serialize)]
struct BridgeTlsRetireRequest<'a> {
    generation: &'a str,
}

#[tauri::command]
fn owner_bridge_tls_disable(state: State<'_, Arc<CoreState>>) -> Result<serde_json::Value, String> {
    let state = state.inner();
    let _auth_operation = state
        .auth_operation
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    ensure_bridge_lifecycle_idle(state)?;
    let owner_token = owner_bridge_session_token(state)?;
    if !cached_owner_session_status(state)? {
        return Err("Owner session is invalid or expired".to_string());
    }

    let status = owner_core_call(
        state,
        owner_token.as_bytes(),
        "GET",
        "/bridge/tls/status",
        None,
    )?;
    let previous_generation = parse_bridge_tls_status(&status.body)?.active_generation;
    let previous_environment = {
        let supervisor_guard = state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        supervisor_guard
            .as_ref()
            .ok_or_else(|| "Core Lite supervisor is unavailable".to_string())?
            .bridge_environment()
    };
    if previous_environment
        .as_ref()
        .and_then(BridgeEnvironment::generation)
        .as_deref()
        != previous_generation.as_deref()
    {
        return Err(
            "Stored Bridge TLS generation and Desktop listener configuration disagree".to_string(),
        );
    }
    if previous_environment.is_none() && previous_generation.is_none() {
        return Ok(serde_json::json!({"enabled": false, "already_disabled": true}));
    }

    restart_core_for_bridge(state, None)?;
    let disabled = owner_core_call(
        state,
        owner_token.as_bytes(),
        "POST",
        "/bridge/tls/disable",
        None,
    );
    if let Err(disable_error) = disabled {
        let active_now = owner_core_call(
            state,
            owner_token.as_bytes(),
            "GET",
            "/bridge/tls/status",
            None,
        )
        .and_then(|response| parse_bridge_tls_status(&response.body));
        match active_now {
            Ok(status) if status.active_generation.is_none() && !status.listener_ready => {}
            Ok(_) => {
                restart_core_for_bridge(state, previous_environment.clone())?;
                return Err(disable_error);
            }
            Err(status_error) => {
                return Err(format!(
                    "Bridge TLS disablement outcome is unknown; the local Bridge listener remains disabled and the generation is retained: {disable_error}; status: {status_error}"
                ));
            }
        }
    }

    let retired_previous = if let Some(previous) = previous_generation.as_deref() {
        let retire_body = serde_json::to_vec(&BridgeTlsRetireRequest {
            generation: previous,
        })
        .map_err(|_| "Unable to prepare previous Bridge TLS retirement request".to_string())?;
        owner_core_call(
            state,
            owner_token.as_bytes(),
            "POST",
            "/bridge/tls/retire",
            Some(&retire_body),
        )
        .is_ok()
    } else {
        true
    };
    Ok(serde_json::json!({
        "enabled": false,
        "previous_generation_retired": retired_previous
    }))
}

#[tauri::command]
fn core_status(state: State<'_, Arc<CoreState>>) -> String {
    state.status()
}

const ICON_SIZE: u32 = 32;

#[derive(Debug, PartialEq, Eq)]
enum TrayAction {
    Open,
    Quit,
    Ignore,
}

fn tray_action(id: &str) -> TrayAction {
    match id {
        "open" => TrayAction::Open,
        "quit" => TrayAction::Quit,
        _ => TrayAction::Ignore,
    }
}

fn tray_icon() -> Image<'static> {
    let petals = [
        (16.0_f32, 7.0_f32),
        (24.5, 13.0),
        (21.5, 23.0),
        (10.5, 23.0),
        (7.5, 13.0),
    ];
    let mut rgba = Vec::with_capacity((ICON_SIZE * ICON_SIZE * 4) as usize);

    for y in 0..ICON_SIZE {
        for x in 0..ICON_SIZE {
            let px = x as f32 + 0.5;
            let py = y as f32 + 0.5;
            let in_petal = petals.iter().any(|(cx, cy)| {
                let dx = px - cx;
                let dy = py - cy;
                dx * dx + dy * dy <= 7.0 * 7.0
            });
            let dx = px - 16.0;
            let dy = py - 16.0;
            let in_center = dx * dx + dy * dy <= 4.5 * 4.5;

            if in_center {
                rgba.extend_from_slice(&[248, 255, 249, 255]);
            } else if in_petal {
                rgba.extend_from_slice(&[35, 177, 112, 255]);
            } else {
                rgba.extend_from_slice(&[0, 0, 0, 0]);
            }
        }
    }

    Image::new_owned(rgba, ICON_SIZE, ICON_SIZE)
}

fn show_window(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.set_focus();
    }
}

// Covers bounded worker/auth cleanup, best-effort session revocation and the 85-second Core drain.
const SHUTDOWN_STARTUP_WORKER_DRAIN_TIMEOUT: Duration = Duration::from_secs(90);
const SHUTDOWN_WORKER_TIMEOUT: Duration = Duration::from_secs(210);

fn revoke_session_during_shutdown(supervisor: &mut CoreSupervisor, token: &Secret) {
    let mut last_error = None;
    for attempt in 0..2 {
        match supervisor.request(
            "POST",
            "/auth/logout",
            None,
            Some(token.as_bytes()),
            None,
            None,
        ) {
            Ok(response) if matches!(response.status, 204 | 401) => return,
            Ok(response) if attempt == 0 && matches!(response.status, 429 | 503) => {
                last_error = Some(format!("Core returned HTTP {}", response.status));
            }
            Ok(response) => {
                eprintln!(
                    "GLAFIRA Core logout failed during shutdown: HTTP {}",
                    response.status
                );
                return;
            }
            Err(error) if attempt == 0 => last_error = Some(error),
            Err(error) => {
                eprintln!("GLAFIRA Core logout failed during shutdown: {error}");
                return;
            }
        }
        thread::sleep(Duration::from_millis(150));
    }
    if let Some(error) = last_error {
        eprintln!("GLAFIRA Core logout failed during shutdown after retry: {error}");
    }
}

fn join_worker_before(slot: &Mutex<Option<JoinHandle<()>>>, deadline: Instant) -> bool {
    loop {
        let finished = {
            let guard = slot.lock().unwrap_or_else(|error| error.into_inner());
            match guard.as_ref() {
                None => return true,
                Some(worker) => worker.is_finished(),
            }
        };
        if finished {
            if let Some(worker) = slot
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .take()
            {
                let _ = worker.join();
            }
            return true;
        }
        if Instant::now() >= deadline {
            return false;
        }
        thread::sleep(Duration::from_millis(20));
    }
}

fn wait_for_shutdown_worker(worker: &mut Option<JoinHandle<()>>, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    loop {
        let finished = match worker.as_ref() {
            None => return true,
            Some(handle) => handle.is_finished(),
        };
        if finished {
            if let Some(handle) = worker.take() {
                let _ = handle.join();
            }
            return true;
        }
        if Instant::now() >= deadline {
            // Keep the JoinHandle owned by main until process exit; do not
            // detach a still-running shutdown worker.
            return false;
        }
        thread::sleep(Duration::from_millis(10));
    }
}

#[tauri::command]
fn get_active_navigation_page(app: tauri::AppHandle) -> Result<Option<String>, String> {
    ui_preferences::get_active_navigation_page(&app)
}

#[tauri::command]
fn set_active_navigation_page(app: tauri::AppHandle, page_id: String) -> Result<(), String> {
    ui_preferences::set_active_navigation_page(&app, page_id)
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(
            tauri_plugin_window_state::Builder::default()
                .with_state_flags(
                    tauri_plugin_window_state::StateFlags::POSITION
                        | tauri_plugin_window_state::StateFlags::SIZE
                        | tauri_plugin_window_state::StateFlags::MAXIMIZED,
                )
                .build(),
        )
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_single_instance::init(|_app, _argv, _cwd| {}))
        .plugin(tauri_plugin_os::init())
        .plugin(tauri_plugin_positioner::init())
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .plugin(tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, None))
        .plugin(tauri_plugin_clipboard_manager::init())
        .manage(Arc::new(CoreState::default()))
        .setup(|app| {
            let core_state = app.state::<Arc<CoreState>>();
            core_state.set_starting();

            // Initialize the tray before starting Core. If tray setup fails,
            // no background process has been created and left behind.
            let open = MenuItem::with_id(
                app,
                "open",
                "Открыть GLAFIRA Server Desktop",
                true,
                None::<&str>,
            )?;
            let quit = MenuItem::with_id(app, "quit", "Выход", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quit])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("GLAFIRA Server Desktop")
                .icon(tray_icon())
                .show_menu_on_left_click(true)
                .on_menu_event(|app, event| match tray_action(event.id.as_ref()) {
                    TrayAction::Open => show_window(app),
                    TrayAction::Quit => app.exit(0),
                    TrayAction::Ignore => {}
                })
                .build(app)?;

            let model_environment = match app.path().app_config_dir() {
                Ok(config_dir) => match ModelRouterSettings::load(&config_dir) {
                    Ok(settings) => match settings.validate() {
                        Ok(environment) => environment,
                        Err(error) => {
                            eprintln!("Optional local Model Router disabled because settings were rejected: {error}");
                            None
                        }
                    },
                    Err(error) => {
                        eprintln!("Optional local Model Router disabled because saved settings are invalid: {error}");
                        None
                    }
                },
                Err(error) => {
                    eprintln!("Optional local Model Router disabled because the app config directory is unavailable: {error}");
                    None
                }
            };
            let cancellation = core_state.cancellation.clone();
            let core_handle = app.handle().clone();
            let executable = app.path().resolve(
                "resources/core-lite/GLAFIRA-Core-Lite.exe",
                BaseDirectory::Resource,
            );
            let data_dir = resolve_core_data_dir(
                env::var_os("LOCALAPPDATA").map(PathBuf::from),
                env::var_os("USERPROFILE")
                    .or_else(|| env::var_os("HOME"))
                    .map(PathBuf::from),
                app.path()
                    .app_local_data_dir()
                    .map_err(|error| error.to_string()),
            );

            if let Ok(data_dir) = data_dir.as_ref() {
                core_state
                    .set_pending_owner_recovery_path(data_dir.join("owner-recovery-id.dpapi"));
            }

            let worker = thread::spawn(move || match (executable, data_dir) {
                (Ok(executable), Ok(data_dir)) => {
                    match CoreSupervisor::start_with_model_environment(&executable, &data_dir, cancellation, model_environment) {
                        Ok(supervisor) => {
                            core_handle
                                .state::<Arc<CoreState>>()
                                .set_supervisor(supervisor);
                        }
                        Err(error)
                            if error.starts_with("Core Lite exited after bind announcement:") =>
                        {
                            eprintln!("GLAFIRA Core Lite stopped during startup: {error}");
                            core_handle.state::<Arc<CoreState>>().set_stopped(error);
                        }
                        Err(error) => {
                            eprintln!("GLAFIRA Core Lite unavailable: {error}");
                            core_handle.state::<Arc<CoreState>>().set_unavailable(error);
                        }
                    }
                }
                (Err(error), _) => {
                    let diagnostic = format!("Core Lite resource path unavailable: {error}");
                    eprintln!("{diagnostic}");
                    core_handle
                        .state::<Arc<CoreState>>()
                        .set_unavailable(diagnostic);
                }
                (_, Err(error)) => {
                    let diagnostic = format!("Core Lite data directory unavailable: {error}");
                    eprintln!("{diagnostic}");
                    core_handle
                        .state::<Arc<CoreState>>()
                        .set_unavailable(diagnostic);
                }
            });
            core_state.set_startup_worker(worker);
            core_state.start_status_monitor(app.handle().clone());
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_active_navigation_page,
            set_active_navigation_page,
            core_status,
            owner_setup_status,
            owner_setup,
            owner_login,
            owner_session_status,
            owner_prepare_update,
            owner_start_device_pairing,
            owner_cancel_device_pairing,
            owner_list_devices,
            owner_approve_device,
            owner_set_device_scope,
            owner_revoke_device,
            owner_bridge_tls_status,
            owner_recovery_status,
            owner_cancel_recovery,
            owner_recover_sessions,
            owner_bridge_tls_rotate,
            owner_bridge_tls_disable,
            owner_logout,
            owner_shared_read,
            owner_memory_list,
            owner_memory_get,
            owner_memory_versions,
            owner_memory_create,
            owner_memory_update,
            owner_memory_delete,
            owner_memory_rollback,
            owner_task_queue_list,
            owner_task_queue_get,
            owner_task_queue_events,
            owner_task_queue_cancel,
            owner_task_queue_retry,
            owner_model_generate,
            owner_model_settings_get,
            owner_model_settings_save,
            owner_model_health,
            owner_cancel_model_generation
        ])
        .build(tauri::generate_context!())
        .expect("failed to build GLAFIRA Server Desktop");

    let shutdown_state = app.state::<Arc<CoreState>>().inner().clone();
    let shutdown_worker = Arc::new(Mutex::new(None::<JoinHandle<()>>));
    let exit_worker = Arc::clone(&shutdown_worker);
    // App::run exits the process directly and never returns, so code after it
    // cannot join the shutdown worker. run_return hands control back only
    // after the event loop exits, allowing Core logout/reaping to finish first.
    let exit_code = app.run_return(move |app, event| {
        if matches!(event, RunEvent::Exit) {
            let mut worker = exit_worker
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            if worker.is_none() {
                let state = app.state::<Arc<CoreState>>().inner().clone();
                *worker = Some(thread::spawn(move || state.shutdown()));
            }
        }
    });
    let shutdown_worker = shutdown_worker
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .take()
        .unwrap_or_else(|| {
            // Defensive fallback if the runtime returns without delivering Exit.
            let state = Arc::clone(&shutdown_state);
            thread::spawn(move || state.shutdown())
        });
    let mut shutdown_worker = Some(shutdown_worker);
    if !wait_for_shutdown_worker(&mut shutdown_worker, SHUTDOWN_WORKER_TIMEOUT) {
        eprintln!("GLAFIRA Desktop shutdown cleanup reached its bounded wait; exiting");
    }
    std::process::exit(exit_code);
}

#[cfg(test)]
mod owner_memory_ipc_tests {
    use super::{owner_memory_path, owner_memory_query_path};

    #[test]
    fn memory_paths_validate_identifiers_and_encode_search_as_utf8_query() {
        assert_eq!(
            owner_memory_path(Some("a1b2c3"), "/versions?limit=20&offset=0").unwrap(),
            "/owner/v1/memory/a1b2c3/versions?limit=20&offset=0"
        );
        assert!(owner_memory_path(Some("../escape"), "").is_err());
        assert!(owner_memory_path(Some(""), "").is_err());
        assert_eq!(
            owner_memory_query_path(Some("amber + resin/шунгит"), 20, 40).unwrap(),
            "/owner/v1/memory?limit=20&offset=40&query=amber%20%2B%20resin%2F%D1%88%D1%83%D0%BD%D0%B3%D0%B8%D1%82"
        );
        assert!(owner_memory_query_path(Some("  "), 20, 0).is_err());
        assert!(owner_memory_query_path(None, 0, 0).is_err());
        assert!(owner_memory_query_path(None, 20, 1001).is_err());
    }
}

#[cfg(test)]
mod bridge_tls_file_tests {
    use super::selected_bridge_tls_paths;
    use std::path::PathBuf;

    #[test]
    fn cancelled_certificate_or_key_selection_has_no_file_paths() {
        assert!(selected_bridge_tls_paths(None, Some(PathBuf::from("key.pem"))).is_none());
        assert!(selected_bridge_tls_paths(Some(PathBuf::from("cert.pem")), None).is_none());
        assert_eq!(
            selected_bridge_tls_paths(
                Some(PathBuf::from("cert.pem")),
                Some(PathBuf::from("key.pem")),
            ),
            Some((PathBuf::from("cert.pem"), PathBuf::from("key.pem"))),
        );
    }

    #[cfg(windows)]
    #[test]
    fn bridge_tls_file_reader_accepts_bounded_regular_files_and_rejects_directories() {
        use super::read_bridge_tls_file;
        use std::time::{SystemTime, UNIX_EPOCH};

        let suffix = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("glafira-bridge-tls-{suffix}"));
        std::fs::create_dir_all(&root).expect("create temp directory");
        let file = root.join("certificate.pem");
        std::fs::write(&file, b"-----BEGIN CERTIFICATE-----\nexample\n")
            .expect("write certificate");
        let contents = read_bridge_tls_file(&file, 128).expect("read bounded PEM file");
        assert_eq!(contents.0, b"-----BEGIN CERTIFICATE-----\nexample\n");
        assert!(read_bridge_tls_file(&file, 8).is_err());
        assert!(read_bridge_tls_file(&root, 128).is_err());
        drop(contents);
        std::fs::remove_dir_all(root).expect("remove temp directory");
    }

    #[cfg(windows)]
    #[test]
    fn bridge_tls_file_reader_rejects_reparse_point_inputs() {
        use super::read_bridge_tls_file;
        use std::os::windows::fs::symlink_file;
        use std::time::{SystemTime, UNIX_EPOCH};

        let suffix = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("glafira-bridge-tls-link-{suffix}"));
        std::fs::create_dir_all(&root).expect("create temp directory");
        let target = root.join("target.pem");
        let link = root.join("link.pem");
        std::fs::write(&target, b"private key test bytes").expect("write target");
        if symlink_file(&target, &link).is_ok() {
            assert!(read_bridge_tls_file(&link, 128).is_err());
        }
        std::fs::remove_dir_all(root).expect("remove temp directory");
    }
}

#[cfg(test)]
mod tests {
    use super::{
        cancel_active_model_generation, device_grant_step_up_action, generate_random_secret,
        owner_device_id_path, owner_device_list_path, parse_cancelled_pairings,
        parse_model_generation_response, parse_owner_initialized, parse_owner_pairing_challenge,
        password_request_body, protect_session_token, tray_action,
        validate_model_generation_request_id, ActiveModelGeneration, CoreHttpResponse, CoreState,
        ModelGenerationMessage, ModelGenerationRequest, ProtectedSessionToken, Secret, TrayAction,
    };
    use std::{
        net::SocketAddr,
        path::PathBuf,
        sync::{atomic::Ordering, Arc},
    };

    #[test]
    fn owner_model_generation_request_validation_is_strict_and_bounded() {
        let valid = ModelGenerationRequest {
            purpose: "assistant".to_string(),
            messages: vec![ModelGenerationMessage {
                role: "user".to_string(),
                content: "Hello".to_string(),
            }],
            profile: Some("default".to_string()),
            max_output_tokens: Some(8192),
        };
        assert!(valid.validate().is_ok());

        let invalid_role = ModelGenerationRequest {
            purpose: "assistant".to_string(),
            messages: vec![ModelGenerationMessage {
                role: "tool".to_string(),
                content: "Hello".to_string(),
            }],
            profile: None,
            max_output_tokens: None,
        };
        assert!(invalid_role.validate().is_err());

        let oversized = ModelGenerationRequest {
            purpose: "assistant".to_string(),
            messages: (0..17)
                .map(|_| ModelGenerationMessage {
                    role: "user".to_string(),
                    content: "x".repeat(64 * 1024),
                })
                .collect(),
            profile: None,
            max_output_tokens: None,
        };
        assert!(oversized.validate().is_err());

        assert!(
            validate_model_generation_request_id("a4d2e7f8-0123-4567-89ab-cdef01234567").is_ok()
        );
        assert!(validate_model_generation_request_id("").is_err());
        assert!(validate_model_generation_request_id("../cancel").is_err());
        assert!(validate_model_generation_request_id(&"a".repeat(65)).is_err());
    }

    #[test]
    fn owner_model_generation_cancellation_is_scoped_to_the_active_request() {
        let state = CoreState::default();
        let cancelled = Arc::new(std::sync::atomic::AtomicBool::new(false));
        *state
            .active_model_generation
            .lock()
            .expect("active model-generation lock") = Some(ActiveModelGeneration {
            request_id: "request-123".to_string(),
            cancelled: Arc::clone(&cancelled),
        });

        assert!(!cancel_active_model_generation(
            &state,
            Some("another-request")
        ));
        assert!(!cancelled.load(Ordering::Acquire));
        assert!(cancel_active_model_generation(&state, Some("request-123")));
        assert!(cancelled.load(Ordering::Acquire));
    }

    #[test]
    fn dropped_model_generation_command_guard_cancels_and_clears_the_active_request() {
        let state = Arc::new(CoreState::default());
        let cancelled = Arc::new(std::sync::atomic::AtomicBool::new(false));
        *state
            .active_model_generation
            .lock()
            .expect("active model-generation lock") = Some(ActiveModelGeneration {
            request_id: "request-456".to_string(),
            cancelled: Arc::clone(&cancelled),
        });
        let guard = super::ActiveModelGenerationGuard {
            state: Arc::clone(&state),
            request_id: "request-456".to_string(),
        };

        drop(guard);

        assert!(cancelled.load(Ordering::Acquire));
        assert!(state
            .active_model_generation
            .lock()
            .expect("active model-generation lock")
            .is_none());
    }

    #[test]
    fn owner_model_generation_response_parser_rejects_unexpected_or_oversized_content() {
        let valid = br#"{"content":"hello","profile":"default","model_id":"local-model","input_tokens":3,"output_tokens":2,"latency_ms":10}"#;
        assert_eq!(
            parse_model_generation_response(valid)
                .expect("valid model response")
                .content,
            "hello"
        );
        let extra = br#"{"content":"hello","profile":"default","model_id":"local-model","input_tokens":3,"output_tokens":2,"latency_ms":10,"secret":"no"}"#;
        assert!(parse_model_generation_response(extra).is_err());
        let large_usage = br#"{"content":"hello","profile":"default","model_id":"local-model","input_tokens":3,"output_tokens":8193,"latency_ms":10}"#;
        assert_eq!(
            parse_model_generation_response(large_usage)
                .unwrap()
                .output_tokens,
            Some(8193)
        );

        let unicode_model_id = format!(
            r#"{{"content":"hello","profile":"default","model_id":"{}","input_tokens":3,"output_tokens":2,"latency_ms":10}}"#,
            "界".repeat(128)
        );
        assert!(unicode_model_id.len() > 128);
        assert!(parse_model_generation_response(unicode_model_id.as_bytes()).is_ok());
        let optional_usage = br#"{"content":"hello","profile":"default","model_id":"local-model","input_tokens":null,"output_tokens":null,"latency_ms":null}"#;
        assert!(parse_model_generation_response(optional_usage).is_ok());
    }

    #[test]
    fn core_recovery_requires_a_previously_ready_process_exit_and_is_bounded() {
        let attempted = std::sync::atomic::AtomicBool::new(false);

        assert!(!super::should_attempt_core_recovery(
            false, false, false, &attempted
        ));
        assert!(!super::should_attempt_core_recovery(
            true, true, false, &attempted
        ));
        assert!(!super::should_attempt_core_recovery(
            true, false, true, &attempted
        ));
        assert!(!attempted.load(Ordering::Acquire));

        assert!(super::should_attempt_core_recovery(
            true, false, false, &attempted
        ));
        assert!(!super::should_attempt_core_recovery(
            true, false, false, &attempted
        ));
    }

    #[test]
    fn owner_device_management_paths_reject_untrusted_identifiers_and_allow_only_fixed_actions() {
        assert_eq!(
            owner_device_id_path("android_0123456789", "approve").unwrap(),
            "/devices/android_0123456789/approve"
        );
        assert_eq!(
            owner_device_id_path("android_0123456789", "revoke-proof").unwrap(),
            "/devices/android_0123456789/revoke-proof"
        );
        assert_eq!(
            owner_device_id_path("android_0123456789", "grant-step-up").unwrap(),
            "/devices/android_0123456789/grant-step-up"
        );
        assert_eq!(
            owner_device_id_path("android_0123456789", "operations-write").unwrap(),
            "/devices/android_0123456789/operations-write"
        );
        assert_eq!(
            owner_device_id_path("android_0123456789", "projects-read").unwrap(),
            "/devices/android_0123456789/projects-read"
        );
        assert!(owner_device_id_path("../other", "approve").is_err());
        assert!(owner_device_id_path("device/id", "revoke").is_err());
        assert!(owner_device_id_path("", "approve").is_err());
        assert!(owner_device_id_path("android_0123456789", "delete").is_err());
    }

    #[test]
    fn device_grant_step_up_action_maps_only_the_two_r2_grants() {
        assert_eq!(
            device_grant_step_up_action("device:operations:write").unwrap(),
            "device.operations_write"
        );
        assert_eq!(
            device_grant_step_up_action("device:projects:read").unwrap(),
            "device.shared_read"
        );
        assert!(device_grant_step_up_action("device:unknown").is_err());
    }

    #[test]
    fn owner_device_list_path_bounds_limit_and_forwards_only_opaque_safe_cursors() {
        assert_eq!(
            owner_device_list_path(100, None).unwrap(),
            "/devices?limit=100"
        );
        assert_eq!(
            owner_device_list_path(50, Some("opaque_cursor_0123-AB")).unwrap(),
            "/devices?limit=50&cursor=opaque_cursor_0123-AB"
        );
        assert!(owner_device_list_path(0, None).is_err());
        assert!(owner_device_list_path(101, None).is_err());
        assert!(owner_device_list_path(50, Some("bad/cursor")).is_err());
        assert!(owner_device_list_path(50, Some("")).is_err());
        assert!(owner_device_list_path(50, Some(&"a".repeat(513))).is_err());
    }

    #[test]
    fn pairing_challenge_parser_returns_only_public_pairing_fields() {
        let pairing_code = "a".repeat(32);
        let challenge = "b".repeat(43);
        let body = serde_json::json!({
            "bridge_enabled": true,
            "bridge_url": "https://192.0.2.10:8765",
            "certificate_sha256": format!("sha256:{}", "c".repeat(64)),
            "pairing_code": pairing_code,
            "challenge": challenge,
            "expires_at": "2026-12-09T12:00:00Z",
            "owner_session_token": "must-not-be-forwarded",
        });
        let parsed = parse_owner_pairing_challenge(body.to_string().as_bytes())
            .expect("valid pairing challenge");
        assert!(parsed.get("owner_session_token").is_none());
        assert_eq!(parsed["bridge_url"], "https://192.0.2.10:8765");
        assert_eq!(
            parsed["certificate_sha256"],
            format!("sha256:{}", "c".repeat(64))
        );
        assert_eq!(parsed["pairing_code"], "a".repeat(32));
        assert_eq!(parsed["challenge"], "b".repeat(43));
    }

    #[test]
    fn pairing_challenge_parser_rejects_disabled_bridge_and_unsafe_endpoint() {
        let disabled = serde_json::json!({
            "bridge_enabled": false,
            "pairing_code": "a".repeat(32),
            "challenge": "b".repeat(43),
            "expires_at": "2026-12-09T12:00:00Z",
        });
        assert!(parse_owner_pairing_challenge(disabled.to_string().as_bytes()).is_err());

        let unsafe_endpoint = serde_json::json!({
            "bridge_enabled": true,
            "bridge_url": "http://192.0.2.10:8765",
            "certificate_sha256": format!("sha256:{}", "c".repeat(64)),
            "pairing_code": "a".repeat(32),
            "challenge": "b".repeat(43),
            "expires_at": "2026-12-09T12:00:00Z",
        });
        assert!(parse_owner_pairing_challenge(unsafe_endpoint.to_string().as_bytes()).is_err());
    }

    #[test]
    fn pairing_cancel_parser_requires_a_cancelled_count() {
        assert_eq!(
            parse_cancelled_pairings(br#"{"cancelled":2}"#).expect("cancel count"),
            2
        );
        assert!(parse_cancelled_pairings(br#"{"ok":true}"#).is_err());
    }

    #[test]
    fn cancel_recovery_tracking_retains_record_when_live_core_probe_fails() {
        let nonce = generate_random_secret(8).expect("test nonce");
        let suffix = nonce
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let path = std::env::temp_dir().join(format!(
            "glafira-owner-recovery-retain-{}-{suffix}.dpapi",
            std::process::id()
        ));
        std::fs::write(&path, b"protected recovery record").expect("write recovery record");
        let state = CoreState::default();
        state.set_pending_owner_recovery_path(path.clone());

        let result = super::cancel_owner_recovery_tracking(&state);
        assert!(result.is_err());
        assert!(
            path.exists(),
            "receipt lookup record must survive a failed live Core probe"
        );
        std::fs::remove_file(path).expect("remove test recovery record");
    }

    #[test]
    fn definitive_recovery_rejection_clears_durable_record_but_preserves_logout_queue() {
        let nonce = generate_random_secret(8).expect("test nonce");
        let suffix = nonce
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let path = std::env::temp_dir().join(format!(
            "glafira-owner-recovery-rejected-{}-{suffix}.dpapi",
            std::process::id()
        ));
        std::fs::write(&path, b"protected recovery record").expect("write recovery record");
        let state = CoreState::default();
        state.set_pending_owner_recovery_path(path.clone());
        *state.pending_owner_recovery_id.lock().unwrap() = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![1, 2, 3]),
            plaintext_len: 32,
        });
        *state.pending_owner_recovery_attempt_id.lock().unwrap() = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![4, 5, 6]),
            plaintext_len: 32,
        });
        *state.pending_owner_recovery_logout_snapshot.lock().unwrap() = Some(vec![vec![7, 8]]);
        *state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap() = Some(vec![9, 10]);
        *state.pending_owner_recovery_login_snapshot.lock().unwrap() = Some(vec![11, 12]);
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap()
            .push(ProtectedSessionToken {
                ciphertext: Secret::new(vec![13, 14]),
                plaintext_len: 48,
            });

        super::clear_rejected_owner_recovery(&state).expect("clear rejected recovery operation");

        assert!(!path.exists());
        assert!(state.pending_owner_recovery_id.lock().unwrap().is_none());
        assert!(state
            .pending_owner_recovery_attempt_id
            .lock()
            .unwrap()
            .is_none());
        assert!(state
            .pending_owner_recovery_logout_snapshot
            .lock()
            .unwrap()
            .is_none());
        assert!(state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap()
            .is_none());
        assert!(state
            .pending_owner_recovery_login_snapshot
            .lock()
            .unwrap()
            .is_none());
        assert_eq!(state.pending_owner_logout_tokens.lock().unwrap().len(), 1);
    }

    #[test]
    fn session_status_reports_unresolved_pending_login_instead_of_false() {
        assert!(super::ensure_no_pending_owner_login(true).is_err());
        assert!(super::ensure_no_pending_owner_login(false).is_ok());
    }

    #[cfg(windows)]
    #[test]
    fn pending_recovery_id_survives_desktop_state_restart_with_dpapi() {
        let nonce = generate_random_secret(8).expect("test nonce");
        let suffix = nonce
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let path = std::env::temp_dir().join(format!(
            "glafira-owner-recovery-{}-{suffix}.dpapi",
            std::process::id()
        ));
        let first_state = CoreState::default();
        first_state.set_pending_owner_recovery_path(path.clone());
        let first = super::get_or_create_owner_recovery_id(&first_state)
            .expect("persist DPAPI-protected recovery ID");

        let restarted_state = CoreState::default();
        restarted_state.set_pending_owner_recovery_path(path.clone());
        let restored = super::load_pending_owner_recovery_id(&restarted_state)
            .expect("load DPAPI-protected recovery ID")
            .expect("pending recovery record exists");
        assert_eq!(first.as_bytes(), restored.as_bytes());

        super::clear_owner_recovery_id(&restarted_state).expect("clear persisted recovery record");
        assert!(!path.exists());
    }

    #[cfg(windows)]
    #[test]
    fn new_recovery_id_snapshots_existing_local_session_credentials() {
        let state = CoreState::default();
        let queued = vec![6_u8; 16];
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .push(ProtectedSessionToken {
                ciphertext: Secret::new(queued.clone()),
                plaintext_len: 48,
            });
        let active = vec![7_u8; 16];
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(active.clone()),
            plaintext_len: 48,
        });

        super::get_or_create_owner_recovery_id(&state)
            .expect("create recovery ID and snapshot covered credentials");

        assert_eq!(
            *state
                .pending_owner_recovery_logout_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()),
            Some(vec![queued]),
        );
        assert_eq!(
            *state
                .pending_owner_recovery_session_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()),
            Some(active),
        );
    }

    #[cfg(windows)]
    #[test]
    fn owner_recovery_id_is_random_reused_and_protected_in_native_memory() {
        let state = CoreState::default();
        let first =
            super::get_or_create_owner_recovery_id(&state).expect("create protected recovery ID");
        let second =
            super::get_or_create_owner_recovery_id(&state).expect("reuse protected recovery ID");
        assert_eq!(first.as_bytes(), second.as_bytes());
        assert_eq!(first.as_bytes().len(), 32);

        let pending = state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let protected = pending.as_ref().expect("protected recovery ID retained");
        assert_eq!(protected.plaintext_len, 32);
        assert_ne!(protected.ciphertext.as_bytes(), first.as_bytes());
        drop(pending);

        super::clear_owner_recovery_id(&state).unwrap();
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_empty());
    }

    #[cfg(windows)]
    #[test]
    fn pending_recovery_id_survives_desktop_restart_and_is_reconciled() {
        let nonce = super::generate_random_secret(8).unwrap();
        let suffix = nonce
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let path = std::env::temp_dir().join(format!(
            "glafira-recovery-{}-{suffix}.dpapi",
            std::process::id(),
        ));
        let original = {
            let state = super::CoreState::default();
            state.set_pending_owner_recovery_path(path.clone());
            super::get_or_create_owner_recovery_id(&state).unwrap()
        };
        assert!(path.exists());

        let restarted = super::CoreState::default();
        restarted.set_pending_owner_recovery_path(path.clone());
        let restored = super::load_pending_owner_recovery_id(&restarted)
            .unwrap()
            .expect("pending operation must be restored after restart");
        assert_eq!(restored.as_bytes(), original.as_bytes());
        super::clear_owner_recovery_id(&restarted).unwrap();
        assert!(!path.exists());
    }

    #[test]
    fn recovery_snapshot_retires_only_credentials_present_when_operation_started() {
        let state = CoreState::default();
        let covered_logout = vec![1_u8; 16];
        let later_logout = vec![2_u8; 16];
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .extend([
                ProtectedSessionToken {
                    ciphertext: Secret::new(covered_logout.clone()),
                    plaintext_len: 48,
                },
                ProtectedSessionToken {
                    ciphertext: Secret::new(later_logout.clone()),
                    plaintext_len: 48,
                },
            ]);
        *state
            .pending_owner_recovery_logout_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(vec![covered_logout]);
        let covered_active = vec![3_u8; 16];
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(covered_active.clone()),
            plaintext_len: 48,
        });
        *state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(covered_active);

        super::retire_recovery_covered_logout_tokens(&state);
        super::retire_recovery_covered_owner_session(&state);

        let pending = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].ciphertext.as_bytes(), later_logout.as_slice());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    #[test]
    fn recovery_snapshot_retires_captured_credentials_after_they_move_to_logout_queue() {
        let state = CoreState::default();
        let covered_active = vec![11_u8; 16];
        let covered_pending_login = vec![12_u8; 16];
        let later_logout = vec![13_u8; 16];

        *state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(covered_active.clone());
        *state
            .pending_owner_recovery_login_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(covered_pending_login.clone());
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = None;
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .extend([
                ProtectedSessionToken {
                    ciphertext: Secret::new(covered_active),
                    plaintext_len: 48,
                },
                ProtectedSessionToken {
                    ciphertext: Secret::new(covered_pending_login),
                    plaintext_len: 48,
                },
                ProtectedSessionToken {
                    ciphertext: Secret::new(later_logout.clone()),
                    plaintext_len: 48,
                },
            ]);

        super::retire_recovery_covered_owner_session(&state);
        super::retire_recovery_covered_pending_login(&state);

        let pending = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].ciphertext.as_bytes(), later_logout.as_slice());
    }

    #[cfg(windows)]
    #[test]
    fn recovery_snapshot_captures_pending_login_identity() {
        let state = CoreState::default();
        let login = super::PendingOwnerLogin {
            protected_token: ProtectedSessionToken {
                ciphertext: Secret::new(vec![21_u8; 16]),
                plaintext_len: 48,
            },
            client_id: "test-client".to_string(),
            request_id: "test-request".to_string(),
        };
        super::store_pending_owner_login(&state, login).expect("store pending login");

        super::get_or_create_owner_recovery_id(&state).expect("create recovery operation");

        assert_eq!(
            *state
                .pending_owner_recovery_login_snapshot
                .lock()
                .unwrap_or_else(|error| error.into_inner()),
            Some(vec![21_u8; 16]),
        );
    }

    #[test]
    fn confirmed_recovery_retires_captured_unreadable_active_token() {
        let state = CoreState::default();
        let recovery_id = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        let protected = vec![31_u8; 16];
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(protected.clone()),
            plaintext_len: 48,
        });
        *state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(protected);

        let receipt = format!(
            r#"{{"status":"committed","recovery_id":"{recovery_id}","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":1}}"#
        );
        let revoked = super::finalize_owner_recovery(&state, receipt.as_bytes(), recovery_id, true)
            .expect("finalize confirmed recovery despite unreadable local token");

        assert_eq!(revoked, 1);
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    #[test]
    fn recovery_snapshot_preserves_a_later_cached_session() {
        let state = CoreState::default();
        let later_active = vec![4_u8; 16];
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(later_active.clone()),
            plaintext_len: 48,
        });
        *state
            .pending_owner_recovery_session_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(vec![5_u8; 16]);

        super::retire_recovery_covered_owner_session(&state);

        assert_eq!(
            state
                .protected_owner_session_token
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .as_ref()
                .expect("later active session is retained")
                .ciphertext
                .as_bytes(),
            later_active.as_slice()
        );
    }

    #[test]
    fn owner_recovery_receipt_requires_matching_id_status_and_completion_time() {
        let expected_id = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        let valid = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#;
        assert_eq!(
            super::parse_owner_recovery_count(valid, expected_id)
                .expect("complete matching receipt"),
            3
        );

        let wrong_id = br#"{"status":"committed","recovery_id":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#;
        assert!(super::parse_owner_recovery_count(wrong_id, expected_id).is_err());

        let uncommitted = br#"{"recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#;
        assert!(super::parse_owner_recovery_count(uncommitted, expected_id).is_err());

        let missing_completion = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","revoked_sessions":3}"#;
        assert!(super::parse_owner_recovery_count(missing_completion, expected_id).is_err());

        let invalid_completion = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"not-a-date","revoked_sessions":3}"#;
        assert!(super::parse_owner_recovery_count(invalid_completion, expected_id).is_err());

        let invalid_calendar_date = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-02-30T10:00:00Z","revoked_sessions":3}"#;
        assert!(super::parse_owner_recovery_count(invalid_calendar_date, expected_id).is_err());
    }

    #[test]
    fn expired_owner_recovery_clears_stale_local_credentials_and_operation_id() {
        let state = CoreState::default();
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![1; 16]),
            plaintext_len: 32,
        });
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![2; 16]),
            plaintext_len: 32,
        });
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .push(ProtectedSessionToken {
                ciphertext: Secret::new(vec![3; 16]),
                plaintext_len: 32,
            });
        *state
            .pending_owner_recovery_logout_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(vec![vec![3; 16]]);

        super::clear_expired_owner_recovery(&state).expect("clear expired recovery state");
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_empty());
    }

    #[test]
    fn explicit_recovery_after_expiry_uses_a_fresh_id_without_reloading_stale_marker() {
        let state = CoreState::default();
        let expired_id = super::Secret::new(b"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa".to_vec());
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) =
            Some(super::protect_session_token(&expired_id).expect("protect expired ID"));
        super::clear_expired_owner_recovery(&state).expect("retire expired operation");
        assert!(state.expired_owner_recovery_marker.load(Ordering::Acquire));

        let fresh_id = super::get_or_create_owner_recovery_id(&state)
            .expect("explicit submission creates a fresh operation");
        assert_ne!(fresh_id.as_bytes(), expired_id.as_bytes());
        assert!(!state.expired_owner_recovery_marker.load(Ordering::Acquire));
        let pending_recovery = state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let stored = pending_recovery
            .as_ref()
            .expect("fresh ID stored in protected memory");
        assert_eq!(
            super::unprotect_session_token(stored)
                .expect("unprotect fresh ID")
                .as_bytes(),
            fresh_id.as_bytes()
        );
    }

    #[test]
    fn expired_recovery_removes_persisted_marker_file() {
        let suffix = super::generate_random_secret(8).expect("random test suffix");
        let path = std::env::temp_dir().join(format!(
            "glafira-expired-recovery-{}-{}.dpapi",
            std::process::id(),
            suffix
                .as_bytes()
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>(),
        ));
        std::fs::write(&path, b"protected test marker").expect("create marker file");
        let state = CoreState::default();
        state.set_pending_owner_recovery_path(path.clone());

        super::clear_expired_owner_recovery(&state).expect("retire expired recovery");
        assert!(
            !path.exists(),
            "expired marker must not be restored after restart"
        );
        assert!(state.expired_owner_recovery_marker.load(Ordering::Acquire));
    }

    #[test]
    fn owner_recovery_status_404_is_read_only_and_keeps_pending_state() {
        let state = CoreState::default();
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![1; 16]),
            plaintext_len: 32,
        });
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![2; 16]),
            plaintext_len: 32,
        });

        let result = super::owner_recovery_status_body(CoreHttpResponse {
            status: 404,
            body: Vec::new(),
        })
        .expect("missing receipt is a known not-found outcome");
        assert!(result.is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
    }

    #[test]
    fn owner_recovery_status_404_keeps_the_pending_operation_locked() {
        let error = match super::require_owner_recovery_status_receipt(CoreHttpResponse {
            status: 404,
            body: Vec::new(),
        }) {
            Err(error) => error,
            Ok(_) => panic!("a missing receipt for a tracked operation must remain pending"),
        };
        assert!(error.starts_with("owner_recovery_pending:"));
    }

    #[test]
    fn owner_recovery_status_server_error_remains_ambiguous() {
        let error = match super::owner_recovery_status_body(CoreHttpResponse {
            status: 503,
            body: br#"{"detail":"temporarily unavailable"}"#.to_vec(),
        }) {
            Err(error) => error,
            Ok(_) => panic!("server error cannot be treated as a committed or absent receipt"),
        };
        assert!(error.starts_with("owner_recovery_outcome_unknown:"));
    }

    #[test]
    fn owner_recovery_status_malformed_receipt_fails_closed() {
        let state = CoreState::default();
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![1; 16]),
            plaintext_len: 32,
        });
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(ProtectedSessionToken {
            ciphertext: Secret::new(vec![2; 16]),
            plaintext_len: 32,
        });

        let body = super::owner_recovery_status_body(CoreHttpResponse {
            status: 200,
            body: b"[]".to_vec(),
        })
        .expect("HTTP success contains a response body")
        .expect("HTTP 200 must carry a receipt");
        assert!(super::finalize_owner_recovery(
            &state,
            body.as_bytes(),
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            false
        )
        .is_err());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
    }

    #[cfg(windows)]
    #[test]
    fn owner_recovery_attempt_identifier_is_replaced_per_submission_and_protected() {
        let state = CoreState::default();
        let first =
            super::set_owner_recovery_attempt_id(&state, "11111111111111111111111111111111")
                .expect("store first submission identifier");
        let retry =
            super::set_owner_recovery_attempt_id(&state, "11111111111111111111111111111111")
                .expect("retain identifier for retransmission");
        assert_eq!(first.as_bytes(), retry.as_bytes());

        let next = super::set_owner_recovery_attempt_id(&state, "22222222222222222222222222222222")
            .expect("replace identifier for a new submission");
        assert_ne!(first.as_bytes(), next.as_bytes());
        let pending = state
            .pending_owner_recovery_attempt_id
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let protected = pending.as_ref().expect("protected attempt identifier");
        assert_ne!(protected.ciphertext.as_bytes(), next.as_bytes());
    }

    #[test]
    fn owner_recovery_request_body_is_json_without_plaintext_intermediates() {
        let body = super::owner_recovery_request_body(
            Some("password with \\\"quotes\\\" and \\\\slashes"),
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            Some("11111111111111111111111111111111"),
        );
        let parsed: serde_json::Value = serde_json::from_slice(body.as_bytes()).unwrap();
        assert_eq!(parsed["recovery_id"], "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
        assert_eq!(
            parsed["password"],
            "password with \\\"quotes\\\" and \\\\slashes"
        );
        assert_eq!(parsed["attempt_id"], "11111111111111111111111111111111");
        let status =
            super::owner_recovery_request_body(None, "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", None);
        let parsed: serde_json::Value = serde_json::from_slice(status.as_bytes()).unwrap();
        assert_eq!(
            parsed,
            serde_json::json!({"recovery_id":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"})
        );

        let control_password = "\0".repeat(1024);
        let escaped = super::owner_recovery_request_body(
            Some(&control_password),
            "cccccccccccccccccccccccccccccccc",
            Some("22222222222222222222222222222222"),
        );
        let parsed: serde_json::Value = serde_json::from_slice(escaped.as_bytes()).unwrap();
        assert_eq!(parsed["password"], control_password);
    }

    #[test]
    fn replayed_recovery_preserves_a_newer_active_local_session() {
        let state = super::CoreState::default();
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(super::ProtectedSessionToken {
            ciphertext: super::Secret::new(vec![1; 16]),
            plaintext_len: 1,
        });
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(super::ProtectedSessionToken {
            ciphertext: super::Secret::new(vec![2; 16]),
            plaintext_len: 1,
        });
        let receipt = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#;
        assert_eq!(
            super::finalize_owner_recovery(
                &state,
                receipt,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                true,
            )
            .unwrap(),
            3,
        );
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap()
            .is_some());
        assert!(state.pending_owner_recovery_id.lock().unwrap().is_none());
    }

    #[test]
    fn committed_recovery_does_not_succeed_when_marker_cannot_be_cleared() {
        let suffix = super::generate_random_secret(8).expect("random test suffix");
        let path = std::env::temp_dir().join(format!(
            "glafira-recovery-clear-failure-{}-{}.dir",
            std::process::id(),
            suffix
                .as_bytes()
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>(),
        ));
        std::fs::create_dir_all(&path).expect("create directory at marker path");
        let state = super::CoreState::default();
        state.set_pending_owner_recovery_path(path.clone());
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(super::ProtectedSessionToken {
            ciphertext: super::Secret::new(vec![2; 16]),
            plaintext_len: 32,
        });

        let receipt = br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#;
        assert!(super::finalize_owner_recovery(
            &state,
            receipt,
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            false,
        )
        .is_err());
        assert!(
            state.pending_owner_recovery_id.lock().unwrap().is_some(),
            "the protected ID must remain available for receipt reconciliation"
        );

        std::fs::remove_dir(path).expect("remove marker-path test directory");
    }

    #[cfg(windows)]
    #[test]
    fn committed_recovery_allocates_a_fresh_id_for_the_next_explicit_submission() {
        let suffix = super::generate_random_secret(8).expect("random test suffix");
        let path = std::env::temp_dir().join(format!(
            "glafira-recovery-rotation-{}-{}.bin",
            std::process::id(),
            suffix
                .as_bytes()
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>(),
        ));
        let state = super::CoreState::default();
        state.set_pending_owner_recovery_path(path.clone());
        let first =
            super::get_or_create_owner_recovery_id(&state).expect("create first recovery ID");
        let first_text = std::str::from_utf8(first.as_bytes())
            .expect("first recovery ID is UTF-8")
            .to_string();
        let receipt = format!(
            r#"{{"status":"committed","recovery_id":"{first_text}","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}}"#
        );
        super::finalize_owner_recovery(&state, receipt.as_bytes(), &first_text, false)
            .expect("finalize previous committed operation");

        let second =
            super::get_or_create_owner_recovery_id(&state).expect("create a fresh recovery ID");
        let second_text =
            std::str::from_utf8(second.as_bytes()).expect("second recovery ID is UTF-8");
        assert_ne!(
            first_text, second_text,
            "a new submission must not replay an old receipt"
        );
        super::clear_owner_recovery_id(&state).expect("clear second recovery ID");
    }

    #[test]
    fn owner_recovery_clears_local_sessions_only_after_a_valid_core_confirmation() {
        let state = super::CoreState::default();
        let protected_token = || super::ProtectedSessionToken {
            ciphertext: super::Secret::new(vec![1; 16]),
            plaintext_len: 1,
        };
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(protected_token());
        *state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(protected_token());
        *state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(super::PendingOwnerLogin {
            protected_token: protected_token(),
            client_id: "test-client".to_string(),
            request_id: "test-request".to_string(),
        });
        state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .push(protected_token());

        assert!(super::finalize_owner_recovery(
            &state,
            b"not-json",
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            false
        )
        .is_err());
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert_eq!(
            state
                .pending_owner_logout_tokens
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .len(),
            1
        );

        assert_eq!(
            super::finalize_owner_recovery(&state, br#"{"status":"committed","recovery_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","completed_at":"2026-12-07T10:00:00Z","revoked_sessions":3}"#, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", false).unwrap(),
            3
        );
        assert!(state
            .pending_owner_recovery_id
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some(),
            "a pending login created after the recovery snapshot must remain available for its own reconciliation"
        );
        assert_eq!(
            state.pending_owner_logout_tokens.lock().unwrap().len(),
            1,
            "an older recovery receipt must not queue a newer pending login for revocation"
        );
    }

    #[test]
    fn login_is_blocked_while_a_prior_session_revocation_is_pending() {
        assert!(super::ensure_no_pending_owner_logout_tokens(1).is_err());
        assert!(super::ensure_no_pending_owner_logout_tokens(0).is_ok());
    }

    #[test]
    fn duplicate_login_is_blocked_while_an_owner_session_is_active() {
        assert!(super::ensure_no_active_owner_session(true).is_err());
        assert!(super::ensure_no_active_owner_session(false).is_ok());
    }

    #[test]
    fn cached_owner_session_status_clears_only_definitively_invalid_sessions() {
        let active = super::CoreHttpResponse {
            status: 200,
            body: br#"{"authenticated":true}"#.to_vec(),
        };
        let inactive = super::CoreHttpResponse {
            status: 200,
            body: br#"{"authenticated":false}"#.to_vec(),
        };
        let revoked = super::CoreHttpResponse {
            status: 401,
            body: b"invalid or expired".to_vec(),
        };
        let unknown = super::CoreHttpResponse {
            status: 503,
            body: b"temporarily unavailable".to_vec(),
        };
        let malformed = super::CoreHttpResponse {
            status: 200,
            body: b"not-json".to_vec(),
        };

        assert!(super::cached_owner_session_is_active(&active).unwrap());
        assert!(!super::cached_owner_session_is_active(&inactive).unwrap());
        assert!(!super::cached_owner_session_is_active(&revoked).unwrap());
        assert!(super::cached_owner_session_is_active(&unknown).is_err());
        assert!(super::cached_owner_session_is_active(&malformed).is_err());
    }

    #[test]
    fn owner_session_status_requires_a_boolean_and_never_coerces_malformed_data() {
        assert_eq!(
            super::parse_owner_session_authenticated(br#"{"authenticated":true}"#),
            Ok(true)
        );
        assert_eq!(
            super::parse_owner_session_authenticated(br#"{"authenticated":false}"#),
            Ok(false)
        );
        assert!(super::parse_owner_session_authenticated(br#"{}"#).is_err());
        assert!(super::parse_owner_session_authenticated(br#"{"authenticated":"true"}"#).is_err());
    }

    #[test]
    fn owner_login_outcome_is_explicit_fresh_value() {
        assert_eq!(super::owner_login_success_outcome(), "fresh");
    }

    #[test]
    fn ambiguous_pending_login_is_queued_for_revocation_not_promoted() {
        let state = CoreState::default();
        let pending = super::PendingOwnerLogin {
            protected_token: super::ProtectedSessionToken {
                ciphertext: Secret::new(b"protected-session-token".to_vec()),
                plaintext_len: 23,
            },
            client_id: "desktop-client".to_string(),
            request_id: "1".repeat(64),
        };
        super::store_pending_owner_login(&state, pending).expect("store pending login");

        super::queue_pending_owner_login_for_logout(&state)
            .expect("queue ambiguous session for revocation");

        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        let queued = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        assert_eq!(queued.len(), 1);
        assert_eq!(queued[0].ciphertext.as_bytes(), b"protected-session-token");
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    fn pending_owner_login_for_test() -> super::PendingOwnerLogin {
        super::PendingOwnerLogin {
            protected_token: super::ProtectedSessionToken {
                ciphertext: Secret::new(vec![7; 16]),
                plaintext_len: 1,
            },
            client_id: "test-client".to_string(),
            request_id: "test-request".to_string(),
        }
    }

    #[test]
    fn native_login_promotes_only_after_a_confirmed_core_commit_response() {
        let state = CoreState::default();
        super::store_pending_owner_login(&state, pending_owner_login_for_test()).unwrap();

        let outcome = super::finalize_owner_login_commit(&state, Ok(()), None, false).unwrap();

        assert_eq!(outcome, super::OwnerLoginCommitOutcome::Fresh);
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_some());
        assert!(state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_empty());
    }

    #[test]
    fn native_login_revokes_an_ambiguous_commit_instead_of_promoting_it() {
        let state = CoreState::default();
        super::store_pending_owner_login(&state, pending_owner_login_for_test()).unwrap();

        let outcome = super::finalize_owner_login_commit(
            &state,
            Err("controlled Core commit response was lost".to_string()),
            Some(Ok("committed".to_string())),
            false,
        )
        .unwrap();

        assert!(matches!(
            outcome,
            super::OwnerLoginCommitOutcome::RevokePending(_)
        ));
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        let queued = state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        assert_eq!(queued.len(), 1);
        assert_eq!(queued[0].ciphertext.as_bytes(), &[7; 16]);
    }

    #[test]
    fn native_login_clears_a_pending_token_only_after_core_confirms_cancellation() {
        let state = CoreState::default();
        super::store_pending_owner_login(&state, pending_owner_login_for_test()).unwrap();

        let outcome = super::finalize_owner_login_commit(
            &state,
            Err("controlled Core commit response was rejected".to_string()),
            Some(Ok("cancelled".to_string())),
            false,
        )
        .unwrap();

        assert!(matches!(outcome, super::OwnerLoginCommitOutcome::Failed(_)));
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .pending_owner_logout_tokens
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_empty());
    }

    #[test]
    fn shutdown_worker_wait_is_bounded() {
        let (started_tx, started_rx) = std::sync::mpsc::channel();
        let (release_tx, release_rx) = std::sync::mpsc::channel();
        let (finished_tx, finished_rx) = std::sync::mpsc::channel();
        let mut worker = Some(std::thread::spawn(move || {
            started_tx.send(()).unwrap();
            release_rx.recv().unwrap();
            finished_tx.send(()).unwrap();
        }));
        started_rx
            .recv_timeout(std::time::Duration::from_secs(1))
            .unwrap();
        let started = std::time::Instant::now();
        let completed =
            super::wait_for_shutdown_worker(&mut worker, std::time::Duration::from_millis(50));
        assert!(!completed);
        assert!(
            worker.is_some(),
            "timed-out shutdown worker handle must remain owned"
        );
        assert!(started.elapsed() >= std::time::Duration::from_millis(50));
        // Keep the worker blocked until the bounded-wait result is captured;
        // the test no longer depends on a second thread being scheduled late.
        release_tx.send(()).unwrap();
        finished_rx
            .recv_timeout(std::time::Duration::from_secs(1))
            .unwrap();
        assert!(super::wait_for_shutdown_worker(
            &mut worker,
            std::time::Duration::from_secs(1)
        ));
        assert!(worker.is_none());
    }

    #[test]
    fn duplicate_instance_diagnostic_survives_the_next_status_poll() {
        let state = CoreState::default();
        let diagnostic = "Another GLAFIRA Desktop process already owns this Core instance";
        state.set_unavailable(diagnostic.to_string());
        state.refresh_status();
        assert_eq!(state.status(), format!("unavailable: {diagnostic}"));
        assert!(state
            .supervisor
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    #[test]
    fn status_poll_does_not_overwrite_a_newer_startup_diagnostic() {
        let state = Arc::new(CoreState::default());
        let diagnostic = "Core Lite data directory unavailable: access denied";
        let hook_state = Arc::clone(&state);
        *state
            .refresh_status_test_hook
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(Box::new(move || {
            hook_state.set_unavailable(diagnostic.to_string());
        }));

        state.refresh_status();
        assert_eq!(state.status(), format!("unavailable: {diagnostic}"));
    }

    #[test]
    fn shutdown_rejects_new_core_requests_before_supervisor_access() {
        let state = CoreState::default();
        state
            .cancellation
            .store(true, std::sync::atomic::Ordering::Release);
        let result = super::core_request(&state, "GET", "/auth/session", None, None, None);
        assert!(matches!(result, Err(error) if error == "Core shutdown is in progress"));
    }

    #[test]
    fn shutdown_rechecks_cancellation_after_acquiring_the_supervisor_lock() {
        let state = CoreState::default();
        let cancellation = Arc::clone(&state.cancellation);
        *state
            .request_lock_test_hook
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(Box::new(move || {
            cancellation.store(true, std::sync::atomic::Ordering::Release);
        }));

        let result = super::core_request(&state, "GET", "/auth/session", None, None, None);
        assert!(matches!(result, Err(error) if error == "Core shutdown is in progress"));
    }

    #[test]
    fn shutdown_allows_only_logout_cleanup_requests() {
        let state = CoreState::default();
        state
            .cancellation
            .store(true, std::sync::atomic::Ordering::Release);
        let ordinary = super::core_request(&state, "GET", "/auth/session", None, None, None);
        assert!(matches!(ordinary, Err(error) if error == "Core shutdown is in progress"));

        let commit = super::core_request_for_auth_cleanup(
            &state,
            "POST",
            "/auth/login/commit",
            b"session-token",
            Some(b"{}"),
        );
        assert!(
            matches!(commit, Err(error) if error == "Unsupported Desktop authentication cleanup request")
        );

        let logout = super::core_request_for_auth_cleanup(
            &state,
            "POST",
            "/auth/logout",
            b"session-token",
            None,
        );
        assert!(matches!(logout, Err(error) if error == "Core Lite is not ready"));

        let unsupported = super::core_request_for_auth_cleanup(
            &state,
            "GET",
            "/auth/session",
            b"session-token",
            Some(b"{}"),
        );
        assert!(
            matches!(unsupported, Err(error) if error == "Unsupported Desktop authentication cleanup request")
        );
    }

    #[test]
    fn shutdown_stops_pending_login_retries_after_the_in_flight_request() {
        let state = CoreState::default();
        state
            .cancellation
            .store(true, std::sync::atomic::Ordering::Release);
        let token = Secret::new(b"session-token".to_vec());
        let started = std::time::Instant::now();

        let commit = super::commit_pending_login(&state, &token, "desktop-client", &"1".repeat(64));
        assert!(matches!(commit, Err(error) if error == "Core shutdown is in progress"));

        let cancel = super::cancel_pending_login(&state, &token, "desktop-client", &"1".repeat(64));
        assert!(matches!(cancel, Err(error) if error == "Core shutdown is in progress"));
        assert!(started.elapsed() < std::time::Duration::from_secs(1));

        let late_pending = super::PendingOwnerLogin {
            protected_token: super::ProtectedSessionToken {
                ciphertext: Secret::new(b"protected".to_vec()),
                plaintext_len: 9,
            },
            client_id: "desktop-client".to_string(),
            request_id: "1".repeat(64),
        };
        let stored = super::store_pending_owner_login(&state, late_pending);
        assert!(matches!(stored, Err(error) if error == "Core shutdown is in progress"));
        assert!(state
            .pending_owner_login
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    #[test]
    fn core_uses_the_existing_documented_local_appdata_directory() {
        let existing = PathBuf::from(r"C:\Users\Owner\AppData\Local");
        let resolved = super::resolve_core_data_dir(
            Some(existing.clone()),
            None,
            Err("fallback must not be used".to_string()),
        )
        .expect("LOCALAPPDATA is available");
        assert_eq!(resolved, existing.join("GLAFIRA").join("Mother"));
    }

    #[test]
    fn core_uses_the_documented_home_directory_fallback() {
        let home = PathBuf::from(r"C:\Users\Owner");
        let resolved = super::resolve_core_data_dir(
            None,
            Some(home.clone()),
            Err("fallback must not be used".to_string()),
        )
        .expect("home directory is available");
        assert_eq!(
            resolved,
            home.join("AppData")
                .join("Local")
                .join("GLAFIRA")
                .join("Mother")
        );
    }

    #[test]
    fn core_uses_tauri_fallback_when_local_appdata_is_missing() {
        let fallback = PathBuf::from(r"C:\fallback\GLAFIRA");
        assert_eq!(
            super::resolve_core_data_dir(None, None, Ok(fallback.clone())),
            Ok(fallback)
        );
    }

    #[test]
    fn core_status_checks_liveness_before_and_after_readiness() {
        assert_eq!(
            super::core_status_from_probe(false, false, false, None),
            "stopped"
        );
        assert_eq!(
            super::core_status_from_probe(true, false, false, None),
            "stopped"
        );
        assert_eq!(
            super::core_status_from_probe(true, true, true, None),
            "ready"
        );
        assert_eq!(
            super::core_status_from_probe(true, false, true, Some("not ready")),
            "degraded: not ready"
        );
    }

    #[test]
    fn stopped_core_status_preserves_a_bounded_startup_diagnostic() {
        let state = super::CoreState::default();
        state.set_stopped(
            "Core Lite exited after bind announcement: exit code 1; stderr: startup failed"
                .to_string(),
        );
        let status = state
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone();
        assert!(status.starts_with("stopped: "));
        assert!(status.contains("exit code 1"));
        assert!(status.contains("startup failed"));

        state.set_stopped("x".repeat(600));
        let bounded = state
            .status_snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone();
        assert!(bounded.starts_with("stopped: "));
        assert!(bounded.len() <= "stopped: ".len() + 500);
    }

    #[test]
    fn startup_discards_setup_token_when_core_reports_existing_owner() {
        let token = Some(Secret::new(b"unused-bootstrap-token".to_vec()));
        let response = super::CoreHttpResponse {
            status: 200,
            body: br#"{"owner_initialized":true}"#.to_vec(),
        };
        let (discarded, checked) = super::retain_setup_token_unless_needed(token, Ok(response));
        assert!(discarded.is_none());
        assert!(checked);

        let token = Some(Secret::new(b"still-needed-bootstrap-token".to_vec()));
        let response = super::CoreHttpResponse {
            status: 200,
            body: br#"{"owner_initialized":false}"#.to_vec(),
        };
        let (retained, checked) = super::retain_setup_token_unless_needed(token, Ok(response));
        assert!(checked);
        assert_eq!(
            retained.as_ref().map(Secret::as_bytes),
            Some(&b"still-needed-bootstrap-token"[..])
        );

        let token = Some(Secret::new(b"retry-after-startup-token".to_vec()));
        let (retained, checked) =
            super::retain_setup_token_unless_needed(token, Err("not ready".into()));
        assert!(!checked);
        assert_eq!(
            retained.as_ref().map(Secret::as_bytes),
            Some(&b"retry-after-startup-token"[..])
        );
    }

    #[test]
    fn setup_status_parser_accepts_only_the_owner_initialized_flag() {
        assert!(!parse_owner_initialized(br#"{"owner_initialized":false}"#).unwrap());
        assert!(parse_owner_initialized(br#"{"owner_initialized":true}"#).unwrap());
        assert!(parse_owner_initialized(br#"{"setup_token":"secret"}"#).is_err());
    }

    #[test]
    fn password_request_body_is_valid_json_without_returning_password_separately() {
        let body = password_request_body("a sufficiently long owner password").unwrap();
        let payload: serde_json::Value =
            serde_json::from_slice(body.as_bytes()).expect("password JSON body");
        assert_eq!(payload["password"], "a sufficiently long owner password");
    }

    #[test]
    fn login_request_uses_random_handoff_request_identifier() {
        let request_id = super::generate_login_request_id().expect("login request ID");
        assert_eq!(request_id.len(), 64);
        assert!(request_id
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)));
        let client_id = "a".repeat(32);
        let login_body = super::login_request_body(
            "a sufficiently long owner password",
            &client_id,
            &request_id,
        )
        .expect("login request body");
        let login_payload: serde_json::Value =
            serde_json::from_slice(login_body.as_bytes()).expect("login request JSON");
        assert_eq!(login_payload["client_id"], client_id);
        assert_eq!(login_payload["request_id"], request_id);
        let handoff_body = super::login_handoff_request_body(&client_id, &request_id)
            .expect("login handoff request body");
        let handoff_payload: serde_json::Value =
            serde_json::from_slice(handoff_body.as_bytes()).expect("handoff request JSON");
        assert_eq!(handoff_payload["client_id"], client_id);
        assert_eq!(handoff_payload["request_id"], request_id);
        assert!(handoff_payload.get("password").is_none());
    }

    #[cfg(windows)]
    #[test]
    fn verbatim_recovery_paths_support_drive_and_unc_paths() {
        use std::os::windows::ffi::OsStringExt;

        let drive = super::windows_verbatim_path(std::path::Path::new(
            r"C:\Users\Owner\AppData\Local\GLAFIRA\Mother\pending.dpapi",
        ))
        .expect("absolute drive path");
        let drive = std::ffi::OsString::from_wide(&drive[..drive.len() - 1]);
        assert_eq!(
            drive.to_string_lossy(),
            r"\\?\C:\Users\Owner\AppData\Local\GLAFIRA\Mother\pending.dpapi"
        );

        let unc = super::windows_verbatim_path(std::path::Path::new(
            r"\\server\share\GLAFIRA\pending.dpapi",
        ))
        .expect("absolute UNC path");
        let unc = std::ffi::OsString::from_wide(&unc[..unc.len() - 1]);
        assert_eq!(
            unc.to_string_lossy(),
            r"\\?\UNC\server\share\GLAFIRA\pending.dpapi"
        );
    }

    #[cfg(windows)]
    #[test]
    fn desktop_instance_lock_rejects_duplicate_process_for_same_client() {
        let client_id = format!(
            "{:032x}",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .expect("clock")
                .as_nanos()
        );
        let first = super::acquire_desktop_instance_lock(&client_id).expect("first lock");
        assert!(super::acquire_desktop_instance_lock(&client_id).is_err());
        drop(first);
        assert!(super::acquire_desktop_instance_lock(&client_id).is_ok());
    }

    #[cfg(windows)]
    #[test]
    fn desktop_session_token_is_protected_in_process_memory() {
        let token = Secret::new(b"desktop-bearer-token-for-testing".to_vec());
        let protected = super::protect_session_token(&token).expect("protect session token");
        assert_ne!(protected.ciphertext.as_bytes(), token.as_bytes());
        let restored = super::unprotect_session_token(&protected).expect("unprotect session token");
        assert_eq!(restored.as_bytes(), token.as_bytes());
    }

    #[cfg(windows)]
    #[test]
    fn shutdown_clears_setup_and_session_secrets_and_loopback_address() {
        let state = CoreState::default();
        *state
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner()) =
            Some(SocketAddr::from(([127, 0, 0, 1], 43123)));
        *state
            .setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) =
            Some(Secret::new(b"ephemeral-setup-token".to_vec()));
        *state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(
            protect_session_token(&Secret::new(b"ephemeral-session-token".to_vec()))
                .expect("protect session token"),
        );

        state.shutdown();

        assert!(state
            .api_address
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .setup_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
        assert!(state
            .protected_owner_session_token
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .is_none());
    }

    #[test]
    fn bridge_restart_refresh_failure_restores_previous_environment() {
        use std::cell::{Cell, RefCell};

        let active_environment = RefCell::new(None::<&str>);
        let restart_calls = RefCell::new(Vec::<Option<&str>>::new());
        let refresh_count = Cell::new(0);

        let result = super::restart_and_refresh_with_rollback(
            Some("previous"),
            Some("staged"),
            |environment| {
                restart_calls.borrow_mut().push(environment);
                *active_environment.borrow_mut() = environment;
                Ok(())
            },
            || {
                let count = refresh_count.get() + 1;
                refresh_count.set(count);
                if count == 1 {
                    Err("injected post-restart refresh failure".to_string())
                } else {
                    Ok(())
                }
            },
        );

        let error = result.expect_err("refresh failure must be reported");
        assert!(error.contains("previous Bridge configuration was restored"));
        assert_eq!(*active_environment.borrow(), Some("previous"));
        assert_eq!(
            *restart_calls.borrow(),
            vec![Some("staged"), Some("previous")]
        );
        assert_eq!(refresh_count.get(), 2);
    }

    #[test]
    fn bridge_disable_refresh_failure_restores_previous_environment() {
        use std::cell::{Cell, RefCell};

        let active_environment = RefCell::new(Some("previous"));
        let restart_calls = RefCell::new(Vec::<Option<&str>>::new());
        let refresh_count = Cell::new(0);

        let result = super::restart_and_refresh_with_rollback(
            Some("previous"),
            None,
            |environment| {
                restart_calls.borrow_mut().push(environment);
                *active_environment.borrow_mut() = environment;
                Ok(())
            },
            || {
                let count = refresh_count.get() + 1;
                refresh_count.set(count);
                if count == 1 {
                    Err("injected disable refresh failure".to_string())
                } else {
                    Ok(())
                }
            },
        );

        let error = result.expect_err("disable refresh failure must be reported");
        assert!(error.contains("previous Bridge configuration was restored"));
        assert_eq!(*active_environment.borrow(), Some("previous"));
        assert_eq!(*restart_calls.borrow(), vec![None, Some("previous")]);
        assert_eq!(refresh_count.get(), 2);
    }

    #[test]
    fn staged_generation_is_retired_only_after_restoration_and_owner_validation() {
        assert!(super::should_retire_staged_generation(true, true));
        assert!(!super::should_retire_staged_generation(false, true));
        assert!(!super::should_retire_staged_generation(true, false));
        assert!(!super::should_retire_staged_generation(false, false));
    }

    #[test]
    fn bridge_restart_retains_uncertain_state_when_rollback_fails() {
        use std::cell::{Cell, RefCell};

        let active_environment = RefCell::new(None::<&str>);
        let restart_calls = RefCell::new(Vec::<Option<&str>>::new());
        let refresh_count = Cell::new(0);

        let result = super::restart_and_refresh_with_rollback(
            Some("previous"),
            Some("staged"),
            |environment| {
                restart_calls.borrow_mut().push(environment);
                if environment == Some("previous") {
                    return Err("injected rollback failure".to_string());
                }
                *active_environment.borrow_mut() = environment;
                Ok(())
            },
            || {
                let count = refresh_count.get() + 1;
                refresh_count.set(count);
                if count == 1 {
                    Err("injected post-restart refresh failure".to_string())
                } else {
                    Ok(())
                }
            },
        );

        let error = result.expect_err("failed rollback must be reported");
        assert!(error.contains("both certificate generations retained"));
        assert_eq!(*active_environment.borrow(), Some("staged"));
        assert_eq!(
            *restart_calls.borrow(),
            vec![Some("staged"), Some("previous")]
        );
        assert_eq!(refresh_count.get(), 2);
    }

    #[test]
    fn bridge_restart_failure_does_not_refresh_desktop_state() {
        use std::cell::Cell;

        let refresh_count = Cell::new(0);
        let result = super::restart_and_refresh_with_rollback(
            Some("previous"),
            Some("staged"),
            |_| Err("injected restart failure".to_string()),
            || {
                refresh_count.set(refresh_count.get() + 1);
                Ok(())
            },
        );

        assert_eq!(
            result.expect_err("restart failure must be reported"),
            "injected restart failure"
        );
        assert_eq!(refresh_count.get(), 0);
    }

    #[test]
    fn tray_exposes_only_open_and_exit_actions() {
        assert_eq!(tray_action("open"), TrayAction::Open);
        assert_eq!(tray_action("quit"), TrayAction::Quit);
        assert_eq!(tray_action("mode_desktop"), TrayAction::Ignore);
        assert_eq!(tray_action("mode_server"), TrayAction::Ignore);
        assert_eq!(tray_action("unknown"), TrayAction::Ignore);
    }
    #[test]
    fn bridge_status_payload_distinguishes_disabled_configured_ready_and_degraded() {
        let disabled = super::BridgeTlsStatus {
            active_generation: None,
            listener_ready: false,
            configuration_error: None,
            certificate_sha256: None,
            not_valid_before: None,
            not_valid_after: None,
        };
        let disabled_value =
            super::bridge_status_payload(&disabled, None, false).expect("disabled Bridge status");
        assert_eq!(disabled_value["state"], "disabled");
        assert_eq!(disabled_value["enabled"], false);
        assert_eq!(disabled_value["bind_host"], serde_json::Value::Null);

        let generation = "a".repeat(32);
        let root = std::env::temp_dir()
            .join("glafira-bridge-status-tests")
            .join(&generation);
        let environment = super::BridgeEnvironment::from_values(
            "192.0.2.10",
            8765,
            &root.join("certificate.pem"),
            &root.join("private-key.pem"),
        )
        .expect("valid Bridge environment");

        let configured = super::BridgeTlsStatus {
            active_generation: Some(generation.clone()),
            listener_ready: false,
            configuration_error: None,
            certificate_sha256: Some("a".repeat(64)),
            not_valid_before: Some("2026-12-01T00:00:00+00:00".to_string()),
            not_valid_after: Some("2027-12-01T00:00:00+00:00".to_string()),
        };
        let configured_value = super::bridge_status_payload(&configured, Some(&environment), false)
            .expect("configured Bridge status");
        assert_eq!(configured_value["state"], "configured_not_ready");
        assert_eq!(configured_value["bind_host"], "192.0.2.10");
        assert_eq!(configured_value["bind_port"], 8765);

        let ready = super::BridgeTlsStatus {
            active_generation: Some(generation.clone()),
            listener_ready: true,
            configuration_error: None,
            certificate_sha256: Some("a".repeat(64)),
            not_valid_before: Some("2026-12-01T00:00:00+00:00".to_string()),
            not_valid_after: Some("2027-12-01T00:00:00+00:00".to_string()),
        };
        let ready_value = super::bridge_status_payload(&ready, Some(&environment), true)
            .expect("ready Bridge status");
        assert_eq!(ready_value["state"], "ready");
        assert_eq!(ready_value["listener_ready"], true);

        let degraded = super::BridgeTlsStatus {
            active_generation: Some(generation),
            listener_ready: false,
            configuration_error: Some("certificate listener unavailable".to_string()),
            certificate_sha256: Some("a".repeat(64)),
            not_valid_before: Some("2026-12-01T00:00:00+00:00".to_string()),
            not_valid_after: Some("2027-12-01T00:00:00+00:00".to_string()),
        };
        let degraded_value = super::bridge_status_payload(&degraded, Some(&environment), false)
            .expect("degraded Bridge status");
        assert_eq!(degraded_value["state"], "degraded");
        let serialized = degraded_value.to_string().to_lowercase();
        for forbidden in ["private_key", "certificate_pem", "token", "private-key.pem"] {
            assert!(!serialized.contains(forbidden));
        }
    }

    #[test]
    fn bridge_status_payload_fails_closed_on_generation_mismatch() {
        let generation = "b".repeat(32);
        let other_generation = "c".repeat(32);
        let root = std::env::temp_dir()
            .join("glafira-bridge-status-tests")
            .join(&generation);
        let environment = super::BridgeEnvironment::from_values(
            "192.0.2.11",
            8766,
            &root.join("certificate.pem"),
            &root.join("private-key.pem"),
        )
        .expect("valid Bridge environment");
        let status = super::BridgeTlsStatus {
            active_generation: Some(other_generation),
            listener_ready: true,
            configuration_error: None,
            certificate_sha256: None,
            not_valid_before: None,
            not_valid_after: None,
        };
        assert!(super::bridge_status_payload(&status, Some(&environment), true).is_err());
        assert!(super::bridge_status_payload(&status, None, false).is_err());
    }

    #[test]
    fn bridge_status_parser_rejects_incomplete_or_inconsistent_status() {
        assert!(
            super::parse_bridge_tls_status(br#"{"enabled":true,"listener_ready":true}"#).is_err()
        );
        assert!(
            super::parse_bridge_tls_status(
                br#"{"enabled":false,"active_generation":null,"listener_ready":false,"configuration_error":7}"#
            )
            .is_err()
        );
        let status = super::parse_bridge_tls_status(
            br#"{"enabled":false,"active_generation":null,"listener_ready":false,"configuration_error":null}"#,
        )
        .expect("valid disabled status");
        assert!(status.active_generation.is_none());
        assert!(status.configuration_error.is_none());
        assert!(status.certificate_sha256.is_none());
        assert!(status.not_valid_before.is_none());
        assert!(status.not_valid_after.is_none());
    }

    #[test]
    fn bridge_status_parser_validates_and_forwards_active_certificate_metadata() {
        let valid = br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null,"certificate_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","not_valid_before":"2026-12-01T00:00:00+00:00","not_valid_after":"2027-12-01T00:00:00+00:00"}"#;
        let status =
            super::parse_bridge_tls_status(valid).expect("valid active certificate metadata");
        assert_eq!(
            status.certificate_sha256.as_deref(),
            Some("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
        );
        assert_eq!(
            status.not_valid_before.as_deref(),
            Some("2026-12-01T00:00:00+00:00")
        );
        assert_eq!(
            status.not_valid_after.as_deref(),
            Some("2027-12-01T00:00:00+00:00")
        );

        let generation = "a".repeat(32);
        let root = std::env::temp_dir()
            .join("glafira-bridge-status-tests")
            .join(&generation);
        let environment = super::BridgeEnvironment::from_values(
            "192.0.2.10",
            8765,
            &root.join("certificate.pem"),
            &root.join("private-key.pem"),
        )
        .expect("valid Bridge environment");
        let payload = super::bridge_status_payload(&status, Some(&environment), true)
            .expect("valid active status payload");
        assert_eq!(payload["certificate_sha256"], "a".repeat(64));
        assert_eq!(payload["not_valid_before"], "2026-12-01T00:00:00+00:00");
        assert_eq!(payload["not_valid_after"], "2027-12-01T00:00:00+00:00");

        let incomplete = br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null}"#;
        assert!(super::parse_bridge_tls_status(incomplete).is_err());
        let invalid: [&[u8]; 5] = [
            &br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null,"certificate_sha256":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","not_valid_before":"2026-12-01T00:00:00+00:00","not_valid_after":"2027-12-01T00:00:00+00:00"}"#[..],
            &br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null,"certificate_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","not_valid_before":"2026-02-30T00:00:00+00:00","not_valid_after":"2027-12-01T00:00:00+00:00"}"#[..],
            &br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null,"certificate_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","not_valid_before":"2027-12-01T00:00:00+00:00","not_valid_after":"2026-12-01T00:00:00+00:00"}"#[..],
            &br#"{"enabled":true,"active_generation":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","listener_ready":true,"configuration_error":null,"certificate_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","not_valid_before":"2026-12-01T00:00:00Z","not_valid_after":"2027-12-01T00:00:00+00:00"}"#[..],
            &br#"{"enabled":false,"active_generation":null,"listener_ready":false,"configuration_error":null,"certificate_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","not_valid_before":null,"not_valid_after":null}"#[..],
        ];
        for payload in invalid {
            assert!(super::parse_bridge_tls_status(payload).is_err());
        }
        assert!(
            super::parse_utc_certificate_timestamp("2024-02-29T12:00:00.123456789+00:00").is_some()
        );
        assert!(super::parse_utc_certificate_timestamp("2023-02-29T12:00:00+00:00").is_none());
    }

    #[test]
    fn pre_update_gate_response_requires_a_verified_restorable_pre_update_archive() {
        let valid = br#"{"update_allowed":true,"verified":true,"status":"verified","kind":"pre_update","integrity_check":"ok","foreign_key_violations":0,"required_table_count":21,"schema_version":1}"#;
        assert!(super::parse_pre_update_gate_response(valid).is_ok());

        let invalid: [&[u8]; 6] = [
            &br#"{"update_allowed":false,"verified":true,"status":"verified","kind":"pre_update","integrity_check":"ok","foreign_key_violations":0,"required_table_count":21,"schema_version":1}"#[..],
            &br#"{"update_allowed":true,"verified":false,"status":"verified","kind":"pre_update","integrity_check":"ok","foreign_key_violations":0,"required_table_count":21,"schema_version":1}"#[..],
            &br#"{"update_allowed":true,"verified":true,"status":"verified","kind":"automatic","integrity_check":"ok","foreign_key_violations":0,"required_table_count":21,"schema_version":1}"#[..],
            &br#"{"update_allowed":true,"verified":true,"status":"verified","kind":"pre_update","integrity_check":"failed","foreign_key_violations":0,"required_table_count":21,"schema_version":1}"#[..],
            &br#"{"update_allowed":true,"verified":true,"status":"verified","kind":"pre_update","integrity_check":"ok","foreign_key_violations":1,"required_table_count":21,"schema_version":1}"#[..],
            &br#"{"update_allowed":true,"verified":true,"status":"verified","kind":"pre_update","integrity_check":"ok","foreign_key_violations":0,"required_table_count":0,"schema_version":1}"#[..],
        ];
        for payload in invalid {
            assert!(super::parse_pre_update_gate_response(payload).is_err());
        }
        assert!(super::parse_pre_update_gate_response(b"not-json").is_err());
    }

    #[test]
    fn owner_task_queue_paths_reject_untrusted_identifiers_and_bound_pagination() {
        assert_eq!(
            super::owner_task_queue_list_path(50, 0).unwrap(),
            "/owner/v1/task-queue?limit=50&offset=0"
        );
        assert_eq!(
            super::owner_task_queue_item_path("task-1", "events").unwrap(),
            "/owner/v1/task-queue/task-1/events"
        );
        assert_eq!(
            super::owner_task_queue_events_path("task-1", 50, 5).unwrap(),
            "/owner/v1/task-queue/task-1/events?limit=50&offset=5"
        );
        assert!(super::owner_task_queue_events_path("task-1", 0, 0).is_err());
        assert!(super::owner_task_queue_events_path("task-1", 101, 0).is_err());
        assert!(super::owner_task_queue_events_path("task-1", 50, 1001).is_err());
        assert_eq!(
            super::owner_task_queue_item_path("task-1", "cancel").unwrap(),
            "/owner/v1/task-queue/task-1/cancel"
        );
        assert!(super::owner_task_queue_list_path(0, 0).is_err());
        assert!(super::owner_task_queue_list_path(101, 0).is_err());
        assert!(super::owner_task_queue_list_path(50, 1001).is_err());
        for id in ["", "..", "../secrets", "task/1", "task?x=1"] {
            assert!(super::owner_task_queue_item_path(id, "get").is_err());
        }
        let too_long = "a".repeat(129);
        assert!(super::owner_task_queue_item_path(&too_long, "get").is_err());
        assert!(super::owner_task_queue_item_path("task-1", "delete").is_err());
    }

    #[test]
    fn owner_task_queue_response_parser_accepts_only_safe_task_metadata() {
        let item = serde_json::json!({
            "task_id": "task-1",
            "task_type": "chat.reply",
            "status": "pending",
            "attempt_count": 0,
            "failure_code": null,
            "created_at": "2026-12-13T10:00:00+00:00",
            "updated_at": "2026-12-13T10:00:00+00:00"
        });
        let parsed =
            super::parse_owner_task_queue_item(&serde_json::to_vec(&item).unwrap(), Some("task-1"))
                .unwrap();
        assert_eq!(parsed["task_id"], "task-1");
        assert!(parsed.get("payload").is_none());
        assert!(parsed.get("idempotency_key").is_none());

        let private = serde_json::json!({
            "task_id": "task-1",
            "task_type": "chat.reply",
            "status": "pending",
            "attempt_count": 0,
            "failure_code": null,
            "created_at": "2026-12-13T10:00:00+00:00",
            "updated_at": "2026-12-13T10:00:00+00:00",
            "payload": {"prompt": "private"}
        });
        assert!(super::parse_owner_task_queue_item(
            &serde_json::to_vec(&private).unwrap(),
            Some("task-1"),
        )
        .is_err());
        assert!(super::parse_owner_task_queue_item(
            &serde_json::to_vec(&item).unwrap(),
            Some("different-task"),
        )
        .is_err());

        let retried = serde_json::json!({
            "task_id": "task-2",
            "task_type": "chat.reply",
            "status": "failed",
            "attempt_count": 6,
            "failure_code": "1provider.timeout",
            "created_at": "2026-12-13T10:00:00+00:00",
            "updated_at": "2026-12-13T10:00:01+00:00"
        });
        assert!(super::parse_owner_task_queue_item(
            &serde_json::to_vec(&retried).unwrap(),
            Some("task-2"),
        )
        .is_ok());

        let malformed_timestamp = serde_json::json!({
            "task_id": "task-3",
            "task_type": "chat.reply",
            "status": "pending",
            "attempt_count": 0,
            "failure_code": null,
            "created_at": "not-a-timestamp",
            "updated_at": "2026-12-13T10:00:00+00:00"
        });
        assert!(super::parse_owner_task_queue_item(
            &serde_json::to_vec(&malformed_timestamp).unwrap(),
            Some("task-3"),
        )
        .is_err());

        let excessive_attempts = serde_json::json!({
            "task_id": "task-4",
            "task_type": "chat.reply",
            "status": "failed",
            "attempt_count": 101,
            "failure_code": "provider.timeout",
            "created_at": "2026-12-13T10:00:00+00:00",
            "updated_at": "2026-12-13T10:00:01+00:00"
        });
        assert!(super::parse_owner_task_queue_item(
            &serde_json::to_vec(&excessive_attempts).unwrap(),
            Some("task-4"),
        )
        .is_err());
    }

    #[test]
    fn owner_task_queue_list_and_event_parsers_enforce_bounds_and_identity() {
        let item = serde_json::json!({
            "task_id": "task-1",
            "task_type": "chat.reply",
            "status": "completed",
            "attempt_count": 1,
            "failure_code": null,
            "created_at": "2026-12-13T10:00:00+00:00",
            "updated_at": "2026-12-13T10:00:01+00:00"
        });
        let page = serde_json::json!({"items":[item],"limit":10,"offset":0});
        assert!(
            super::parse_owner_task_queue_list(&serde_json::to_vec(&page).unwrap(), 10, 0,).is_ok()
        );
        assert!(
            super::parse_owner_task_queue_list(&serde_json::to_vec(&page).unwrap(), 20, 0,)
                .is_err()
        );

        let event = serde_json::json!({
            "event_id": 1,
            "task_id": "task-1",
            "from_status": null,
            "to_status": "pending",
            "occurred_at": "2026-12-13T10:00:00+00:00"
        });
        let events = serde_json::json!({"items":[event]});
        assert!(super::parse_owner_task_queue_events(
            &serde_json::to_vec(&events).unwrap(),
            "task-1",
        )
        .is_ok());
        assert!(super::parse_owner_task_queue_events(
            &serde_json::to_vec(&events).unwrap(),
            "task-2",
        )
        .is_err());

        let oversized_page = serde_json::json!({
            "items": (0..101).map(|_| event.clone()).collect::<Vec<_>>()
        });
        assert!(super::parse_owner_task_queue_events(
            &serde_json::to_vec(&oversized_page).unwrap(),
            "task-1",
        )
        .is_err());
        let duplicate_ids = serde_json::json!({
            "items": [event.clone(), event]
        });
        assert!(super::parse_owner_task_queue_events(
            &serde_json::to_vec(&duplicate_ids).unwrap(),
            "task-1",
        )
        .is_err());
    }

    #[test]
    fn owner_task_queue_http_statuses_map_to_stable_non_secret_errors() {
        assert!(super::owner_task_queue_status_error(404).starts_with("task_not_found"));
        assert!(super::owner_task_queue_status_error(409).starts_with("task_conflict"));
        assert!(super::owner_task_queue_status_error(429).starts_with("task_queue_busy"));
        assert!(super::owner_task_queue_status_error(503).starts_with("task_queue_busy"));
        assert!(!super::owner_task_queue_status_error(500).contains("secret"));
    }

    #[test]
    fn owner_shared_read_path_is_domain_identifier_and_pagination_allowlisted() {
        assert_eq!(
            super::owner_shared_read_path("projects", None, None, None).unwrap(),
            "/owner/v1/projects?limit=50"
        );
        assert_eq!(
            super::owner_shared_read_path("tasks", None, Some(100), Some("opaque_cursor_0123-AB"))
                .unwrap(),
            "/owner/v1/tasks?limit=100&cursor=opaque_cursor_0123-AB"
        );
        assert_eq!(
            super::owner_shared_read_path("tasks", Some("task-1"), None, None).unwrap(),
            "/owner/v1/tasks/task-1"
        );
        assert!(super::owner_shared_read_path("devices", None, None, None).is_err());
        assert!(super::owner_shared_read_path("projects", Some("../secrets"), None, None).is_err());
        assert!(super::owner_shared_read_path("tasks", Some(".."), None, None).is_err());
        assert!(super::owner_shared_read_path("tasks", Some(""), None, None).is_err());
        assert!(
            super::owner_shared_read_path("projects", Some("project-1"), Some(50), None).is_err()
        );
        assert!(
            super::owner_shared_read_path("projects", Some("project-1"), None, Some("cursor"))
                .is_err()
        );
        assert!(super::owner_shared_read_path("projects", None, Some(0), None).is_err());
        assert!(super::owner_shared_read_path("projects", None, Some(101), None).is_err());
        assert!(super::owner_shared_read_path("projects", None, None, Some("bad/cursor")).is_err());
        assert!(super::owner_shared_read_path("projects", None, None, Some("")).is_err());
        assert!(
            super::owner_shared_read_path("projects", None, None, Some(&"a".repeat(513))).is_err()
        );
    }
}

#[cfg(test)]
mod shutdown_worker_tests {
    use super::{
        join_worker_before, SHUTDOWN_STARTUP_WORKER_DRAIN_TIMEOUT, SHUTDOWN_WORKER_TIMEOUT,
    };
    use std::sync::Mutex;
    use std::thread;
    use std::time::{Duration, Instant};

    #[test]
    fn shutdown_worker_budget_covers_all_sequential_drain_phases() {
        let startup_and_status = SHUTDOWN_STARTUP_WORKER_DRAIN_TIMEOUT;
        let authentication = Duration::from_secs(20);
        let core_graceful = Duration::from_secs(85);
        let forced_exit = Duration::from_secs(5);
        let reader_cleanup = Duration::from_secs(4);

        assert!(startup_and_status >= core_graceful + forced_exit);
        assert!(
            SHUTDOWN_WORKER_TIMEOUT
                >= startup_and_status
                    + authentication
                    + core_graceful
                    + forced_exit
                    + reader_cleanup
        );
    }

    #[test]
    fn timed_out_worker_handle_is_retained_and_joined_after_completion() {
        let worker = Mutex::new(Some(thread::spawn(|| {
            thread::sleep(Duration::from_millis(120));
        })));

        assert!(!join_worker_before(
            &worker,
            Instant::now() + Duration::from_millis(10)
        ));
        assert!(worker.lock().expect("worker slot").is_some());

        thread::sleep(Duration::from_millis(140));
        assert!(join_worker_before(
            &worker,
            Instant::now() + Duration::from_secs(1)
        ));
        assert!(worker.lock().expect("worker slot").is_none());
    }
}
