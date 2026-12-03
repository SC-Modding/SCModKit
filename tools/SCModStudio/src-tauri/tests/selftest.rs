//! sc-mod-studio.exe --selftest: no window; the sidecar, the three templates, opening a mod, a game folder refused.
use std::process::Command;

#[test]
fn selftest_passes() {
    let out = Command::new(env!("CARGO_BIN_EXE_sc-mod-studio")).arg("--selftest").output().unwrap();
    let text = String::from_utf8_lossy(&out.stdout);
    let lines: Vec<&str> = text.lines().filter(|l| !l.trim().is_empty()).collect();
    assert!(lines.len() >= 11, "{}", text);
    for l in &lines {
        assert!(l.ends_with(": ok"), "{}", text);
    }
    // the Mod Maker's own selftest lines: machine translation can run, and Convert makes its copy
    assert!(lines.contains(&"translate: ok"), "{}", text);
    assert!(lines.contains(&"convert: ok"), "{}", text);
    // the Rigs section: a new rig made, opened and saved with no kit mistakes
    assert!(lines.contains(&"rig: ok"), "{}", text);
    // its preview: the kit's own rig reads the new rig, and its shader comes back
    assert!(lines.contains(&"preview: ok"), "{}", text);
    // its motion: a generator saved, its keys baked, the recipe given back
    assert!(lines.contains(&"motion: ok"), "{}", text);
    assert!(out.status.success(), "{}", text);
    let file = std::env::temp_dir().join("scmk_studio_selftest.txt");
    assert_eq!(std::fs::read_to_string(file).unwrap().trim(), text.trim());
}
