//! The Python sidecar as a process: one JSON request per line on its stdin, one answer per line on its stdout.
//! Started on the first call; after a crash or a timeout it is gone, and the next call starts it again.
use std::fmt;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use serde_json::{json, Value};

/// How to start the sidecar: a program, its arguments, extra environment.
#[derive(Debug, Clone)]
pub struct SidecarCmd {
    pub program: PathBuf,
    pub args: Vec<String>,
    pub env: Vec<(String, String)>,
}

impl SidecarCmd {
    /// The built sidecar (scmk-sidecar.exe).
    pub fn program(program: PathBuf) -> Self {
        SidecarCmd { program, args: Vec::new(), env: Vec::new() }
    }

    /// Python with the sidecar's script (working on the repo).
    pub fn python(script: &Path) -> Self {
        SidecarCmd { program: PathBuf::from("python"), args: vec!["-I".into(), script.to_string_lossy().into()], env: Vec::new() }
    }

    pub fn with_env(mut self, key: &str, value: &str) -> Self {
        self.env.push((key.into(), value.into()));
        self
    }

    /// The built sidecar next to the app when it's there, otherwise Python with the repo's script.
    pub fn find(app_dir: &Path, repo_dir: Option<&Path>) -> Option<Self> {
        let built = app_dir.join(if cfg!(windows) { "scmk-sidecar.exe" } else { "scmk-sidecar" });
        if built.is_file() {
            return Some(Self::program(built));
        }
        let script = repo_dir?.join("tools").join("SCModStudio").join("sidecar").join("scmk_sidecar.py");
        script.is_file().then(|| Self::python(&script))
    }
}

#[derive(Debug)]
pub enum SidecarError {
    /// It couldn't be started (no Python, no program).
    Start(String),
    /// No answer in time: it was stopped and starts again on the next call.
    Timeout(String),
    /// It ended (the last lines it wrote to stderr).
    Crashed(String),
    /// It answered with an error.
    Remote { kind: String, message: String },
    /// An answer that isn't one.
    Protocol(String),
}

impl fmt::Display for SidecarError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            SidecarError::Start(why) => write!(f, "the Studio's helper couldn't start: {}", why),
            SidecarError::Timeout(method) => write!(f, "the Studio's helper didn't answer in time ({}); it starts again on the next step", method),
            SidecarError::Crashed(tail) if tail.is_empty() => write!(f, "the Studio's helper stopped; it starts again on the next step"),
            SidecarError::Crashed(tail) => write!(f, "the Studio's helper stopped ({}); it starts again on the next step", tail),
            SidecarError::Remote { message, .. } => write!(f, "{}", message),
            SidecarError::Protocol(why) => write!(f, "the Studio's helper gave a strange answer: {}", why),
        }
    }
}

struct Running {
    child: Child,
    stdin: ChildStdin,
    lines: Receiver<String>,
    stderr: Arc<Mutex<Vec<String>>>,
}

pub struct Sidecar {
    cmd: SidecarCmd,
    running: Option<Running>,
    next_id: u64,
    startup: Duration,
}

impl Sidecar {
    /// How long a start may take before its first answer: the onefile helper unpacks itself and, on a first run, the
    /// antivirus scans it, which can take longer than a call's own time on a slow PC (a timeout kills it and leaves
    /// its unpacked folder behind).
    pub const STARTUP: Duration = Duration::from_secs(60);

    pub fn new(cmd: SidecarCmd) -> Self {
        Sidecar { cmd, running: None, next_id: 0, startup: Self::STARTUP }
    }

    /// Another start allowance (tests).
    pub fn with_startup(mut self, startup: Duration) -> Self {
        self.startup = startup;
        self
    }

    fn start(&mut self) -> Result<(), SidecarError> {
        let mut c = Command::new(&self.cmd.program);
        c.args(&self.cmd.args).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        for (k, v) in &self.cmd.env {
            c.env(k, v);
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            c.creation_flags(0x0800_0000); // CREATE_NO_WINDOW: no console flashing up
        }
        let mut child = c.spawn().map_err(|e| SidecarError::Start(format!("{} ({})", self.cmd.program.display(), e)))?;
        let stdin = child.stdin.take().unwrap();
        let stdout = child.stdout.take().unwrap();
        let err = child.stderr.take().unwrap();
        let (tx, lines) = mpsc::channel();
        thread::spawn(move || {
            for line in BufReader::new(stdout).lines() {
                match line {
                    Ok(l) => {
                        if tx.send(l).is_err() {
                            break;
                        }
                    }
                    Err(_) => break,
                }
            }
        });
        let stderr = Arc::new(Mutex::new(Vec::new()));
        let keep = stderr.clone();
        thread::spawn(move || {
            // bytes, read to the end: a line that isn't UTF-8 (the console's code page) is kept as best it can be
            let mut r = BufReader::new(err);
            let mut buf = Vec::new();
            while matches!(r.read_until(b'\n', &mut buf), Ok(n) if n > 0) {
                let line = String::from_utf8_lossy(&buf).trim_end().to_string();
                buf.clear();
                let mut k = keep.lock().unwrap();
                k.push(line);
                if k.len() > 20 {
                    k.remove(0);
                }
            }
        });
        self.running = Some(Running { child, stdin, lines, stderr });
        Ok(())
    }

    /// Stops it and gives the last line it wrote to stderr. `graceful`: its stdin closed, it ends by itself and cleans
    /// up after itself (the built program unpacks into %TEMP%\_MEI*, which a kill leaves behind, about 115 MB), killed
    /// only if it hasn't within 3 s. Not graceful (it hung or broke): killed at once.
    fn stop(&mut self, graceful: bool) -> String {
        match self.running.take() {
            Some(r) => {
                let Running { mut child, stdin, lines, stderr } = r;
                drop(stdin);
                let since = Instant::now();
                while graceful && since.elapsed() < Duration::from_secs(3) {
                    if let Ok(Some(_)) = child.try_wait() {
                        break;
                    }
                    thread::sleep(Duration::from_millis(30));
                }
                let _ = child.kill(); // nothing when it has ended already
                let _ = child.wait();
                drop(lines);
                thread::sleep(Duration::from_millis(50)); // its last stderr lines
                let tail = stderr.lock().unwrap();
                tail.iter().rev().find(|l| !l.trim().is_empty()).cloned().unwrap_or_default()
            }
            None => String::new(),
        }
    }

    /// One request: its result, or why not within `timeout` (progress lines it may send are passed over).
    pub fn call(&mut self, method: &str, params: Value, timeout: Duration) -> Result<Value, SidecarError> {
        self.exchange(method, params, timeout, false, &mut |_| {})
    }

    /// A long job (a download, a translation): its progress lines go to `on_progress` as they come, and the time
    /// allowed (`idle`) counts from the last line, not from the start.
    pub fn call_long(&mut self, method: &str, params: Value, idle: Duration, on_progress: &mut dyn FnMut(Value))
                     -> Result<Value, SidecarError> {
        self.exchange(method, params, idle, true, on_progress)
    }

    fn exchange(&mut self, method: &str, params: Value, timeout: Duration, long: bool,
                on_progress: &mut dyn FnMut(Value)) -> Result<Value, SidecarError> {
        if self.running.is_none() {
            self.start()?;
            // the start first, with its own allowance (a ping); the request then keeps its own time
            let startup = self.startup;
            self.round("ping", json!({}), startup, false, &mut |_| {})?;
        }
        self.round(method, params, timeout, long, on_progress)
    }

    fn round(&mut self, method: &str, params: Value, timeout: Duration, long: bool,
             on_progress: &mut dyn FnMut(Value)) -> Result<Value, SidecarError> {
        self.next_id += 1;
        let id = self.next_id;
        let line = json!({"id": id, "method": method, "params": params}).to_string() + "\n";
        let wrote = {
            let r = self.running.as_mut().unwrap();
            r.stdin.write_all(line.as_bytes()).and_then(|_| r.stdin.flush())
        };
        if wrote.is_err() {
            return Err(SidecarError::Crashed(self.stop(false)));
        }
        let mut deadline = Instant::now() + timeout;
        loop {
            let left = deadline.saturating_duration_since(Instant::now());
            let got = self.running.as_ref().unwrap().lines.recv_timeout(left);
            match got {
                Ok(text) => {
                    let answer: Value = serde_json::from_str(&text).map_err(|e| SidecarError::Protocol(e.to_string()))?;
                    if answer["id"] != json!(id) {
                        continue; // an answer to an earlier request that timed out
                    }
                    if let Some(p) = answer.get("progress") {
                        if long {
                            deadline = Instant::now() + timeout;
                            on_progress(p.clone());
                        }
                        continue;
                    }
                    if let Some(e) = answer.get("error") {
                        return Err(SidecarError::Remote {
                            kind: e["kind"].as_str().unwrap_or("failed").into(),
                            message: e["message"].as_str().unwrap_or("").into(),
                        });
                    }
                    return Ok(answer.get("result").cloned().unwrap_or(Value::Null));
                }
                Err(RecvTimeoutError::Timeout) => {
                    self.stop(false);
                    return Err(SidecarError::Timeout(method.into()));
                }
                Err(RecvTimeoutError::Disconnected) => return Err(SidecarError::Crashed(self.stop(false))),
            }
        }
    }
}

impl Drop for Sidecar {
    fn drop(&mut self) {
        self.stop(true);
    }
}
