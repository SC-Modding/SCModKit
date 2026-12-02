//! Game profiles: a game folder the user adds, which the Studio never writes into.
use std::fs;
use std::path::Path;

use studio_core::profiles::{self, Profile};

fn game(root: &Path, exe: &str) -> std::path::PathBuf {
    let g = root.join("My Game é");
    fs::create_dir_all(g.join("game")).unwrap();
    fs::create_dir_all(g.join("renpy")).unwrap();
    fs::write(g.join(exe), b"").unwrap();
    g
}

#[test]
fn detects_a_game_folder() {
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "SaintlyCorruption.exe");
    let p = profiles::detect(&g).unwrap();
    assert_eq!(p.name, "SaintlyCorruption");
    assert_eq!(p.exe, g.join("SaintlyCorruption.exe"));
    assert_eq!(p.folder, g);
}

#[test]
fn not_a_game_without_renpy() {
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "X.exe");
    fs::remove_dir_all(g.join("renpy")).unwrap();
    assert!(profiles::detect(&g).is_none());
}

#[test]
fn inside_game_is_true_below_the_folder() {
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "X.exe");
    let ps = vec![profiles::detect(&g).unwrap()];
    assert!(profiles::inside_game(&g, &ps));
    assert!(profiles::inside_game(&g.join("mods").join("NewMod"), &ps));   // not there yet: still inside
    assert!(profiles::inside_game(&g.join("game").join("..").join("mods"), &ps));
    assert!(!profiles::inside_game(dir.path(), &ps));
    assert!(!profiles::inside_game(&dir.path().join("My Game é2"), &ps));
}

#[test]
fn profiles_round_trip_and_a_bad_file_is_empty() {
    let dir = tempfile::tempdir().unwrap();
    let ps = vec![Profile { id: "x".into(), name: "X".into(), folder: dir.path().join("g"), exe: dir.path().join("g/X.exe") }];
    profiles::save(dir.path(), &ps).unwrap();
    assert_eq!(profiles::load(dir.path()), ps);
    fs::write(dir.path().join("profiles.json"), b"{broken").unwrap();
    assert!(profiles::load(dir.path()).is_empty());
}

#[test]
fn inside_game_sees_verbatim_paths() {
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "X.exe");
    let ps = vec![profiles::detect(&g).unwrap()];
    let verbatim = format!(r"\\?\{}", g.join("game").join("mods").display());
    assert!(profiles::inside_game(Path::new(&verbatim), &ps));
}

#[cfg(windows)]
#[test]
fn inside_game_follows_junctions() {
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "X.exe");
    let ps = vec![profiles::detect(&g).unwrap()];
    let link = dir.path().join("work link");
    let ok = std::process::Command::new("cmd").args(["/C", "mklink", "/J"]).arg(&link).arg(g.join("game"))
        .output().unwrap().status.success();
    assert!(ok);
    assert!(profiles::inside_game(&link.join("mods").join("NewMod"), &ps));
}

#[test]
fn a_game_folder_is_seen_without_a_profile() {
    // before the user adds the game, its folder is still the game's: found by what is on disk
    let dir = tempfile::tempdir().unwrap();
    let g = game(dir.path(), "X.exe");
    assert!(profiles::inside_game(&g.join("game").join("mods").join("NewMod"), &[]));
    assert!(!profiles::inside_game(&dir.path().join("elsewhere"), &[]));
}
