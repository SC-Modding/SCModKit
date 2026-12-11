//! The sidecar as a process: requests and answers, a crash, a hang. Runs the real Python sidecar.
use std::path::PathBuf;
use std::time::{Duration, Instant};

use serde_json::json;
use studio_core::sidecar::{Sidecar, SidecarCmd, SidecarError};

pub fn script() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("sidecar").join("scmk_sidecar.py")
}

fn sidecar() -> Sidecar {
    Sidecar::new(SidecarCmd::python(&script()).with_env("SCMK_SIDECAR_TEST", "1"))
}

#[test]
fn ping_answers() {
    let mut s = sidecar();
    let r = s.call("ping", json!({}), Duration::from_secs(10)).unwrap();
    assert_eq!(r["studio_sidecar"], env!("CARGO_PKG_VERSION"));          // the Studio's own version, as the sidecar says it
}

#[test]
fn an_error_answer_is_a_remote_error() {
    let mut s = sidecar();
    match s.call("nope", json!({}), Duration::from_secs(10)) {
        Err(SidecarError::Remote { kind, .. }) => assert_eq!(kind, "bad_request"),
        other => panic!("{:?}", other),
    }
}

#[test]
fn a_crash_is_an_error_then_it_restarts() {
    let mut s = sidecar();
    assert!(matches!(s.call("debug.crash", json!({}), Duration::from_secs(10)), Err(SidecarError::Crashed(_))));
    assert!(s.call("ping", json!({}), Duration::from_secs(10)).is_ok());
}

#[test]
fn a_slow_start_is_waited_for_then_calls_keep_their_timeout() {
    // 0.9.23's review: the onefile helper unpacks and is scanned on a first run; its start has its own allowance
    // (STARTUP, 60 s), so a short call that happens to start it doesn't time out, kill it and leak its unpack
    assert_eq!(Sidecar::STARTUP, Duration::from_secs(60));
    let fx = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests").join("fixtures").join("slow_start_sidecar.py");
    let mut s = Sidecar::new(SidecarCmd::python(&fx)).with_startup(Duration::from_secs(20));
    assert!(s.call("ping", json!({}), Duration::from_millis(500)).is_ok());      // a 2 s start, a 0.5 s call
    let t = Instant::now();
    assert!(s.call("ping", json!({}), Duration::from_millis(500)).is_ok());
    assert!(t.elapsed() < Duration::from_millis(500));
}

#[test]
fn a_hang_times_out_then_it_restarts() {
    let mut s = sidecar();
    let t = Instant::now();
    assert!(matches!(s.call("debug.sleep", json!({"seconds": 30}), Duration::from_secs(2)), Err(SidecarError::Timeout(_))));
    assert!(t.elapsed() < Duration::from_secs(5));
    assert!(s.call("ping", json!({}), Duration::from_secs(10)).is_ok());
}

#[test]
fn odd_bytes_on_stderr_change_nothing() {
    // a traceback in the console's code page (not UTF-8) must not stop the Studio reading it, nor kill the sidecar
    let mut s = sidecar();
    for _ in 0..3 {
        assert!(matches!(s.call("debug.stderr", json!({}), Duration::from_secs(10)), Err(SidecarError::Remote { .. })));
    }
    assert!(s.call("ping", json!({}), Duration::from_secs(10)).is_ok());
}

#[test]
fn no_python_is_a_start_error() {
    let mut s = Sidecar::new(SidecarCmd::program(PathBuf::from("Z:/no/such/scmk-sidecar.exe")));
    assert!(matches!(s.call("ping", json!({}), Duration::from_secs(10)), Err(SidecarError::Start(_))));
}

#[test]
fn non_latin_round_trips() {
    let mut s = sidecar();
    let dir = tempfile::tempdir().unwrap();
    let out = dir.path().join("Моды é");
    std::fs::create_dir_all(&out).unwrap();
    let r = s.call("mod.new", json!({"template": "NoCodeRules", "mod_id": "SelfName", "name": "Святая", "author": "me",
                                     "out": out}), Duration::from_secs(20)).unwrap();
    let folder = r["folder"].as_str().unwrap();
    let opened = s.call("mod.open", json!({"folder": folder}), Duration::from_secs(20)).unwrap();
    assert_eq!(opened["info"]["name"], "Святая");
}

#[test]
fn call_long_waits_from_the_last_line() {
    // a line every 0.7 s for 2.1 s, 1 s allowed between lines: it waits, and every line arrives
    let mut s = sidecar();
    let mut seen = Vec::new();
    let r = s
        .call_long("debug.progress", json!({"n": 3, "every": 0.7}), Duration::from_secs(1), &mut |p| seen.push(p["done"].clone()))
        .unwrap();
    assert_eq!(r["sent"], 3);
    assert_eq!(seen, vec![json!(1), json!(2), json!(3)]);
}

#[test]
fn call_long_times_out_when_quiet() {
    let mut s = sidecar();
    let t = Instant::now();
    let r = s.call_long("debug.sleep", json!({"seconds": 30}), Duration::from_secs(1), &mut |_| {});
    assert!(matches!(r, Err(SidecarError::Timeout(_))), "{:?}", r);
    assert!(t.elapsed() < Duration::from_secs(10));
    assert!(s.call("ping", json!({}), Duration::from_secs(10)).is_ok());
}

#[test]
fn a_short_call_skips_progress_lines() {
    let mut s = sidecar();
    let r = s.call("debug.progress", json!({"n": 2, "every": 0.1}), Duration::from_secs(10)).unwrap();
    assert_eq!(r["sent"], 2);
}
