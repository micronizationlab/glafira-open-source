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
    #[cfg(test)]
    endpoint: String,
    stdout_reader: Option<JoinHandle<()>>,
    stderr_reader: Option<JoinHandle<()>>,
    log_path: PathBuf,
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
            #[cfg(test)]
            endpoint: format!("http://{LOOPBACK_HOST}:{port}"),
            stdout_reader,
            stderr_reader,
            log_path,
            #[cfg(windows)]
            _process_job: process_job,
        })
    }

    #[cfg(test)]
    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    pub fn is_running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub fn is_ready(&mut self) -> bool {
        self.is_running() && health_ready(self.address)
    }

    pub fn shutdown(&mut self) {
        stop_child(
            &mut self.child,
            &mut self.stdout_reader,
            &mut self.stderr_reader,
        );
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

fn health_ready(address: SocketAddr) -> bool {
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
        "GET /health/ready HTTP/1.1\r\nHost: {}:{}\r\nConnection: close\r\n\r\n",
        LOOPBACK_HOST,
        address.port()
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }

    let mut reader = BufReader::new(stream);
    let Some(status_line) = read_http_line(&mut reader, deadline, MAX_LINE_BYTES) else {
        return false;
    };
    let status_text = String::from_utf8_lossy(&status_line);
    let mut header_bytes = status_line.len();
    let mut headers = Vec::new();
    loop {
        let Some(line) = read_http_line(&mut reader, deadline, MAX_LINE_BYTES) else {
            return false;
        };
        header_bytes = header_bytes.saturating_add(line.len());
        if header_bytes > MAX_HEADER_BYTES {
            return false;
        }
        if line == b"\r\n" {
            break;
        }
        let Ok(header) = std::str::from_utf8(&line) else {
            return false;
        };
        let Some((name, value)) = header.trim_end().split_once(':') else {
            return false;
        };
        headers.push((name.trim().to_string(), value.trim().to_string()));
    }

    let Some(length) = headers
        .iter()
        .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
        .and_then(|(_, value)| value.parse::<usize>().ok())
        .filter(|length| *length <= MAX_BODY_BYTES)
    else {
        return false;
    };
    let Some(body) = read_http_bytes(&mut reader, deadline, length) else {
        return false;
    };
    readiness_payload_is_ready(status_text.trim_end(), &headers, &body)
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
) -> Option<Vec<u8>> {
    let mut line = Vec::new();
    loop {
        let remaining = deadline.checked_duration_since(Instant::now())?;
        if remaining.is_zero() {
            return None;
        }
        reader.get_ref().set_read_timeout(Some(remaining)).ok()?;
        let mut byte = [0_u8; 1];
        reader.read_exact(&mut byte).ok()?;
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
) -> Option<Vec<u8>> {
    let mut body = Vec::with_capacity(length);
    while body.len() < length {
        let remaining = deadline.checked_duration_since(Instant::now())?;
        if remaining.is_zero() {
            return None;
        }
        reader.get_ref().set_read_timeout(Some(remaining)).ok()?;
        let mut byte = [0_u8; 1];
        reader.read_exact(&mut byte).ok()?;
        body.push(byte[0]);
    }
    Some(body)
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

        let mut supervisor = CoreSupervisor::start(
            Path::new(&executable),
            &data_dir,
            Arc::new(AtomicBool::new(false)),
        )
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
        supervisor.shutdown();
        assert!(!supervisor.is_ready());

        let _ = fs::remove_dir_all(&data_dir);
    }
}
