use std::{
    fs::{self, File, OpenOptions},
    io::{self, BufRead, BufReader, Read, Write},
    net::{SocketAddr, TcpStream},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{self, RecvTimeoutError},
        Arc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

const STARTUP_TIMEOUT: Duration = Duration::from_secs(60);
const READINESS_TIMEOUT: Duration = Duration::from_secs(90);
const LOOPBACK_HOST: &str = "127.0.0.1";
const MAX_LOG_BYTES: u64 = 1024 * 1024;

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

pub struct CoreSupervisor {
    child: Child,
    address: SocketAddr,
    endpoint: String,
    stdout_reader: Option<JoinHandle<()>>,
    stderr_reader: Option<JoinHandle<()>>,
    log_path: PathBuf,
    readiness_deadline_elapsed: bool,
    #[cfg(windows)]
    _process_job: WindowsProcessJob,
}

impl CoreSupervisor {
    pub fn start(
        executable: &Path,
        data_dir: &Path,
        cancellation: Arc<AtomicBool>,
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
        let mut command = Command::new(executable);
        command
            .current_dir(data_dir)
            .env_clear()
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .env("GLAFIRA_CORE_PROFILE", "local")
            .env("GLAFIRA_CORE_HOST", LOOPBACK_HOST)
            .env("GLAFIRA_CORE_PORT", "0")
            .env("GLAFIRA_DATA_DIR", data_dir);

        // Do not pass the desktop process's arbitrary environment or credentials
        // into the Core process. Only Windows system and temporary-directory values
        // required by the bundled executable are inherited.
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

        let readiness_deadline_elapsed = match wait_until_ready(&mut child, port, &cancellation) {
            Ok(deadline_elapsed) => deadline_elapsed,
            Err(error) => {
                stop_child(&mut child, &mut stdout_reader, &mut stderr_reader);
                return Err(with_log(error, &log_path));
            }
        };

        Ok(Self {
            child,
            address: SocketAddr::from(([127, 0, 0, 1], port)),
            endpoint: format!("http://{LOOPBACK_HOST}:{port}"),
            stdout_reader,
            stderr_reader,
            log_path,
            readiness_deadline_elapsed,
            #[cfg(windows)]
            _process_job: process_job,
        })
    }

    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    pub fn is_running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub fn is_ready(&mut self) -> bool {
        if !self.is_running() {
            return false;
        }
        let ready = health_ready(self.address);
        update_readiness_deadline_elapsed(&mut self.readiness_deadline_elapsed, ready);
        ready
    }

    pub fn shutdown(&mut self) {
        stop_child(
            &mut self.child,
            &mut self.stdout_reader,
            &mut self.stderr_reader,
        );
    }

    pub fn diagnostic(&self) -> String {
        let message = if self.readiness_deadline_elapsed {
            "Core Lite is still initializing; the initial readiness deadline elapsed"
        } else {
            "Core Lite process is alive but its API is not ready"
        };
        with_log(message.to_string(), &self.log_path)
    }
}

impl Drop for CoreSupervisor {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn terminate(child: &mut Child) {
    if matches!(child.try_wait(), Ok(None) | Err(_)) {
        let _ = child.kill();
    }
    let _ = child.wait();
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
    // Python json.dumps emits optional spaces between JSON tokens. The startup
    // record has fixed scalar fields; normalize ASCII whitespace before matching.
    let compact = line
        .chars()
        .filter(|character| !character.is_ascii_whitespace())
        .collect::<String>();
    let prefix = r#"{"event":"mother_core_socket_bound","host":"127.0.0.1","port":"#;
    let port_text = compact
        .strip_prefix(prefix)
        .and_then(|value| value.strip_suffix('}'))
        .ok_or_else(|| "Core Lite did not announce an exact 127.0.0.1 bind".to_string())?;
    let port = port_text
        .parse::<u16>()
        .map_err(|_| "Core Lite announced an invalid port".to_string())?;
    if port == 0 {
        return Err("Core Lite announced port zero instead of its bound port".to_string());
    }
    Ok(port)
}

fn wait_until_ready(
    child: &mut Child,
    port: u16,
    cancellation: &AtomicBool,
) -> Result<bool, String> {
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    let deadline = Instant::now() + READINESS_TIMEOUT;

    while Instant::now() < deadline {
        if cancellation.load(Ordering::Acquire) {
            return Err("Core Lite readiness wait was cancelled".to_string());
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                return Err(format!("Core Lite exited before readiness: {status}"));
            }
            Err(error) => return Err(format!("cannot inspect Core Lite process: {error}")),
            Ok(None) => {}
        }

        if health_ready(address) {
            return Ok(false);
        }
        thread::sleep(Duration::from_millis(100));
    }

    // Keep the live process under supervision. The background status monitor
    // continues probing readiness, so slow first-run SQLite initialization does
    // not force a restart or terminate a healthy-but-still-starting Core.
    Ok(true)
}

fn health_ready(address: SocketAddr) -> bool {
    let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_millis(300)) else {
        return false;
    };
    let _ = stream.set_read_timeout(Some(Duration::from_millis(500)));
    let request = format!(
        "GET /health/ready HTTP/1.1\r\nHost: {}:{}\r\nConnection: close\r\n\r\n",
        LOOPBACK_HOST,
        address.port()
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }

    let mut status_line = String::new();
    BufReader::new(stream).read_line(&mut status_line).is_ok()
        && (status_line.starts_with("HTTP/1.1 200") || status_line.starts_with("HTTP/1.0 200"))
}

fn update_readiness_deadline_elapsed(deadline_elapsed: &mut bool, ready: bool) {
    if ready {
        // A successful probe supersedes the initial startup deadline. If a
        // later probe fails, report degraded rather than "still initializing".
        *deadline_elapsed = false;
    }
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
    use super::{parse_bound_port, CoreSupervisor};
    use std::{
        env, fs,
        io::Cursor,
        path::Path,
        process,
        sync::{atomic::AtomicBool, Arc},
    };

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
    }

    #[test]
    fn successful_readiness_clears_the_initialization_timeout_state() {
        let mut deadline_elapsed = true;
        super::update_readiness_deadline_elapsed(&mut deadline_elapsed, true);
        assert!(!deadline_elapsed);
        super::update_readiness_deadline_elapsed(&mut deadline_elapsed, false);
        assert!(!deadline_elapsed);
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

        let mut supervisor = CoreSupervisor::start(
            Path::new(&executable),
            &data_dir,
            Arc::new(AtomicBool::new(false)),
        )
        .expect("packaged Core Lite should start and pass its readiness probe");
        assert!(supervisor.is_ready());
        assert!(supervisor.endpoint().starts_with("http://127.0.0.1:"));
        supervisor.shutdown();
        assert!(!supervisor.is_ready());

        let _ = fs::remove_dir_all(&data_dir);
    }
}
