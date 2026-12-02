//! The mod being worked on: new, open, save through the sidecar; never inside a game folder.
use std::fs;
use std::path::PathBuf;

use studio_core::profiles;
use studio_core::project::{self, Project};
use studio_core::sidecar::{Sidecar, SidecarCmd};

fn sidecar() -> Sidecar {
    let script = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("sidecar").join("scmk_sidecar.py");
    Sidecar::new(SidecarCmd::python(&script))
}

fn a_game(root: &std::path::Path) -> Vec<profiles::Profile> {
    let g = root.join("Game");
    fs::create_dir_all(g.join("game")).unwrap();
    fs::create_dir_all(g.join("renpy")).unwrap();
    fs::write(g.join("Game.exe"), b"").unwrap();
    vec![profiles::detect(&g).unwrap()]
}

fn made(s: &mut Sidecar, out: &std::path::Path, ps: &[profiles::Profile]) -> Project {
    project::new_mod(s, ps, "NoCodeRules", "SelfRules", "", "me", out).unwrap()
}

#[test]
fn new_inside_a_game_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mods = dir.path().join("Game").join("mods");
    let e = project::new_mod(&mut s, &ps, "NoCodeRules", "SelfRules", "", "me", &mods).unwrap_err();
    assert!(e.message.contains("game folder"), "{}", e.message);
    assert!(!mods.exists());
}

#[test]
fn save_inside_a_game_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    p.folder = dir.path().join("Game").join("mods").join("SelfRules");
    assert!(project::save(&mut s, &ps, &mut p).is_err());
    assert!(!p.folder.exists());
}

#[test]
fn save_marks_clean() {
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    assert!(!p.dirty);
    p.info["version"] = "0.2.0".into();
    p.dirty = true;
    assert_eq!(project::save(&mut s, &[], &mut p).unwrap(), Vec::<String>::new());
    assert!(!p.dirty);
    assert_eq!(project::open(&mut s, &p.folder).unwrap().info["version"], "0.2.0");
}

#[test]
fn check_unsaved_changes_writes_nothing() {
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    let before = fs::read(p.folder.join("scmk.json")).unwrap();
    p.data["rules"] = serde_json::json!([{"when": "no_such_event", "do": []}]);
    assert!(!project::check(&mut s, &mut p).unwrap().is_empty());
    assert!(!p.errors.is_empty());
    assert_eq!(fs::read(p.folder.join("scmk.json")).unwrap(), before);
}

#[test]
fn open_a_non_mod_is_an_error() {
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let e = project::open(&mut s, dir.path()).unwrap_err();
    assert!(e.message.contains("not a mod"), "{}", e.message);
}
