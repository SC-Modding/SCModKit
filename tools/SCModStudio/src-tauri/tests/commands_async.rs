//! Every command runs off the window's thread (Tauri runs a plain command on the main thread: a 10 s wait for the
//! sidecar would freeze the window).
#[test]
fn every_command_is_async() {
    let src = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/src/commands.rs")).unwrap();
    let marks: Vec<&str> = src.lines().map(str::trim).filter(|l| l.starts_with("#[tauri::command")).collect();
    assert!(marks.len() >= 33, "{:?}", marks);
    for m in marks {
        assert_eq!(m, "#[tauri::command(async)]");
    }
}
