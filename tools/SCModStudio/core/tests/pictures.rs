//! The game's pictures for the previews: listed from its loose files and its archives, read into memory, nothing
//! written.
use std::fs;
use std::path::{Path, PathBuf};

use studio_core::pictures;
use studio_core::profiles::{self, Profile};

/// A test archive by its name; on disk it ends in ".fixture" (kit 1.1.0: the game reads every .rpa under its folders
/// at boot, and the modder download carries this repo).
fn fixture(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests").join("fixtures").join(format!("{}.fixture", name))
}

/// A game: images/a.png and images/x.png loose, images/x.png (other bytes) and a.txt, b/c.txt in game/pics.rpa.
fn a_game(root: &Path) -> Profile {
    let g = root.join("Game");
    fs::create_dir_all(g.join("game").join("images").join("sub")).unwrap();
    fs::create_dir_all(g.join("renpy")).unwrap();
    fs::write(g.join("Game.exe"), b"").unwrap();
    fs::write(g.join("game").join("images").join("a.png"), b"loose a").unwrap();
    fs::write(g.join("game").join("images").join("x.png"), b"loose x").unwrap();
    fs::write(g.join("game").join("images").join("sub").join("n.txt"), b"not a picture").unwrap();
    fs::write(g.join("game").join("images").join("sub").join("c.WEBP"), b"webp").unwrap();
    fs::copy(fixture("small.rpa"), g.join("game").join("pics.rpa")).unwrap();
    profiles::detect(&g).unwrap()
}

fn files(dir: &Path) -> Vec<(PathBuf, u64, std::time::SystemTime)> {
    let mut out = Vec::new();
    for e in fs::read_dir(dir).unwrap() {
        let e = e.unwrap();
        let m = e.metadata().unwrap();
        if m.is_dir() {
            out.extend(files(&e.path()));
        } else {
            out.push((e.path(), m.len(), m.modified().unwrap()));
        }
    }
    out.sort();
    out
}

#[test]
fn list_reads_loose_and_archives() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    assert_eq!(pictures::list(&g), ["images/a.png", "images/sub/c.WEBP", "images/x.png"]);
}

#[test]
fn read_prefers_loose() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    assert_eq!(pictures::read(&g, "images/x.png").unwrap(), b"loose x");
    fs::remove_file(g.folder.join("game").join("images").join("x.png")).unwrap();
    assert_eq!(pictures::read(&g, "images/x.png").unwrap(), (0u8..=255).collect::<Vec<u8>>());
    assert!(pictures::read(&g, "images/none.png").is_err());
}

#[test]
fn read_stays_in_the_game() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    fs::write(dir.path().join("secret.png"), b"not the game's").unwrap();
    for name in ["../secret.png", "images/../../secret.png", "/secret.png", "C:/secret.png", r"images\..\..\secret.png"] {
        assert!(pictures::read(&g, name).is_err(), "{}", name);
    }
    assert!(pictures::read(&g, "images/sub/n.txt").is_err());       // pictures only
}

#[test]
fn reading_writes_nothing() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let before = files(dir.path());
    pictures::list(&g);
    for name in ["images/a.png", "images/x.png", "images/sub/c.WEBP"] {
        pictures::read(&g, name).unwrap();
    }
    assert_eq!(files(dir.path()), before);
}

#[test]
fn a_broken_archive_is_skipped() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    fs::write(g.folder.join("game").join("broken.rpa"), b"RPA-3.0 nonsense").unwrap();
    assert_eq!(pictures::list(&g), ["images/a.png", "images/sub/c.WEBP", "images/x.png"]);
}

#[test]
fn the_mods_own_pictures_from_its_assets() {
    let dir = tempfile::tempdir().unwrap();
    let m = dir.path().join("MyMod");
    fs::create_dir_all(m.join("assets").join("MyMod").join("sub")).unwrap();
    fs::write(m.join("assets").join("MyMod").join("sub").join("a.png"), b"mine").unwrap();
    fs::write(dir.path().join("x.png"), b"not the mod's").unwrap();
    assert_eq!(pictures::mod_picture(&m, "sub/a.png").unwrap(), b"mine");
    for name in ["../../x.png", "/x.png", "sub/none.png", "sub/a.txt"] {
        assert!(pictures::mod_picture(&m, name).is_err(), "{}", name);
    }
}
