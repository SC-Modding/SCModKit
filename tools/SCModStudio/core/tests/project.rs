//! The mod being worked on: new, open, save through the sidecar; never inside a game folder.
use std::fs;
use std::path::PathBuf;

use studio_core::live;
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

#[test]
fn open_keeps_the_order_of_the_parts() {
    // scmk.json's parts keep their order through the core (the Mod Maker's saved files have it)
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let p = made(&mut s, dir.path(), &[]);
    let text = "{\n  \"title\": \"T\",\n  \"game\": \">=0.15\",\n  \"rules\": [\n    {\n      \"on\": \"orgasm\",\n      \"add\": {\n        \"stamina\": 1\n      }\n    }\n  ],\n  \"numbers\": {\n    \"ZED\": 1,\n    \"ALPHA\": 2\n  }\n}\n";
    fs::write(p.folder.join("scmk.json"), text).unwrap();
    let mut p = project::open(&mut s, &p.folder).unwrap();
    // since 0.9.21 (issue #1) "game" opens into mod.json, and scmk.json keeps the kit range first, as its guard
    let keys: Vec<&String> = p.data.as_object().unwrap().keys().collect();
    assert_eq!(keys, ["kit", "title", "rules", "numbers", "settings", "statuses", "skills", "texts"]);
    p.dirty = true;
    project::save(&mut s, &[], &mut p).unwrap();
    let want = text.replace("  \"game\": \">=0.15\",\n", "").replacen("{\n", "{\n  \"kit\": \">=0.3\",\n", 1);
    assert_eq!(fs::read_to_string(p.folder.join("scmk.json")).unwrap(), want);
    assert!(fs::read_to_string(p.folder.join("mod.json")).unwrap().contains("\"game\": \">=0.15\""));
}

#[test]
fn save_with_mistakes_saves() {
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    p.data["rules"] = serde_json::json!([{"on": "no_such_event"}]);
    p.dirty = true;
    assert!(!project::save(&mut s, &[], &mut p).unwrap().is_empty());
    assert!(!p.dirty);
    assert!(fs::read_to_string(p.folder.join("scmk.json")).unwrap().contains("no_such_event"));
}

// ---- 1.1: Try it links the game ---------------------------------------------------------------------------------
fn a_link() -> live::Link {
    live::Link { token: "t1".into(), mod_folder: "SelfRules".into(), written: 1_800_000_000, studio_pid: 7 }
}

fn now() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs_f64()
}

fn heartbeat(game: &std::path::Path, time: f64) {
    fs::create_dir_all(game.join("scmk_live")).unwrap();
    fs::write(game.join("scmk_live").join("state.json"),
              serde_json::to_vec(&serde_json::json!({"token": "t1", "time": time, "mod": "SelfRules", "where": "play",
                                                     "seq": 0})).unwrap()).unwrap();
}

#[test]
fn try_writes_the_link_before_starting() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    let game = ps[0].folder.clone();
    let mut linked_at_start = Vec::new();
    project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, Some(&a_link()), &mut |_, _| {
        linked_at_start.push(live::read_link(&game));
        Ok(())
    })
    .unwrap();
    assert_eq!(linked_at_start, vec![Some(a_link())]);                  // there before the game reads it
    assert!(game.join("mods").join("SelfRules").join("scmk.json").is_file());
}

#[test]
fn try_while_alive_starts_no_second_game() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    heartbeat(&ps[0].folder, now());
    let mut started = 0;
    let said = project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, Some(&a_link()), &mut |_, _| {
        started += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(started, 0);
    assert_eq!(said, vec!["applied to the running game"]);
    assert!(!ps[0].folder.join("mods").join("SelfRules").exists());     // the link sends the saved files, not Try it
}

#[test]
fn the_first_mistake_of_a_saved_mod_and_broken_json() {
    // review of 1.1, Critical 1: the live link's check before scmk.json goes; broken JSON (a comma missed in
    // Notepad) made the sidecar's open fail, which read as "no mistake" and sent it
    let dir = tempfile::tempdir().unwrap();
    let mut s = sidecar();
    let p = made(&mut s, dir.path(), &[]);
    assert_eq!(project::first_mistake(&mut s, &p.folder), None);
    fs::write(p.folder.join("scmk.json"), b"{\"rules\": [").unwrap();
    assert!(project::first_mistake(&mut s, &p.folder).is_some());
}

#[test]
fn try_while_starting_starts_no_second_game() {
    // review of 1.1, Important 3a: Try it again while the linked game is still starting (no heartbeat yet)
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    let link = live::Link { written: now() as u64, ..a_link() };
    live::write_link(&ps[0].folder, &link).unwrap();
    let mut started = 0;
    let said = project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, Some(&link), &mut |_, _| {
        started += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(started, 0);
    assert_eq!(said, vec!["the game is starting: it gets what you saved"]);
    // a link written long ago with no heartbeat: that game never came; Try it starts one
    let old = live::Link { written: now() as u64 - 300, ..a_link() };
    live::write_link(&ps[0].folder, &old).unwrap();
    project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, Some(&old), &mut |_, _| {
        started += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(started, 1);
}

#[test]
fn try_again_after_the_game_quit() {
    // Review Focus 5: the game closed (its last heartbeat 10 s old): Try it starts it again
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    heartbeat(&ps[0].folder, now() - 10.0);
    let mut started = 0;
    project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, Some(&a_link()), &mut |_, _| {
        started += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(started, 1);
    assert_eq!(live::read_link(&ps[0].folder), Some(a_link()));
}

#[test]
fn try_in_game_installs_and_starts() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    let mut started = Vec::new();
    let said = project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, None, &mut |exe, cwd| {
        started.push((exe.to_path_buf(), cwd.to_path_buf()));
        Ok(())
    })
    .unwrap();
    assert!(said.iter().any(|l| l == "switched SelfRules on"), "{:?}", said);
    assert!(dir.path().join("Game").join("mods").join("SelfRules").join("scmk.json").is_file());
    assert_eq!(started, vec![(ps[0].exe.clone(), ps[0].folder.clone())]);
}

#[test]
fn try_in_game_with_mistakes_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let mut s = sidecar();
    let mut p = made(&mut s, dir.path(), &[]);
    p.data["rules"] = serde_json::json!([{"on": "no_such_event"}]);
    let mut started = 0;
    let e = project::try_in_game(&mut s, &ps, &mut p, &ps[0].id, None, &mut |_, _| {
        started += 1;
        Ok(())
    })
    .unwrap_err();
    assert!(e.message.contains("mistakes"), "{}", e.message);
    assert_eq!(started, 0);
    assert!(!dir.path().join("Game").join("mods").exists());
}

#[test]
fn a_long_job_refuses_other_steps_until_it_ends() {
    // while a translation runs, a Save or an edit sent from the window would bring back the data from before it
    let busy = project::Busy::default();
    assert!(busy.check().is_ok());
    {
        let _job = busy.start("A translation").unwrap();
        let e = busy.check().unwrap_err();
        assert!(e.message.starts_with("A translation is running"), "{}", e.message);
        assert!(busy.start("A download").is_err());
    }
    assert!(busy.check().is_ok());
    let _again = busy.start("A download").unwrap();
}

// ---- 1.0.6: the guided Convert's Try it and its doc links ---------------------------------------------------------

#[test]
fn convert_try_refuses_a_copy_inside_a_game() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let copy = dir.path().join("Game").join("mods").join("SelfOld");
    fs::create_dir_all(&copy).unwrap();
    fs::write(copy.join("mod.json"), b"{}").unwrap();
    let e = project::check_copy(&copy, &ps).unwrap_err();
    assert!(e.message.contains("game folder"), "{}", e.message);
}

#[test]
fn convert_try_refuses_a_folder_without_mod_json() {
    let dir = tempfile::tempdir().unwrap();
    let ps = a_game(dir.path());
    let copy = dir.path().join("SelfOld_kit").join("SelfOld");
    let e = project::check_copy(&copy, &ps).unwrap_err();
    assert!(e.message.contains("make the copy first"), "{}", e.message);
    fs::create_dir_all(&copy).unwrap();
    assert!(project::check_copy(&copy, &ps).is_err());
    fs::write(copy.join("mod.json"), b"{}").unwrap();
    assert!(project::check_copy(&copy, &ps).is_ok());
}

#[test]
fn open_doc_refuses_outside_docs() {
    let dir = tempfile::tempdir().unwrap();
    let docs = dir.path().join("docs");
    fs::create_dir_all(docs.join("code")).unwrap();
    fs::write(docs.join("code").join("CONVERT.md"), b"# x").unwrap();
    fs::write(dir.path().join("README.md"), b"# outside").unwrap();
    fs::write(docs.join("code").join("x.txt"), b"x").unwrap();
    let ok = project::resolve_doc(&docs, "docs/code/CONVERT.md").unwrap();
    assert!(ok.starts_with(docs.canonicalize().unwrap()), "{}", ok.display());
    for bad in ["../README.md", "docs/../../README.md", "docs/../README.md", r"C:\x.md", "/x.md", "docs/code/x.txt",
                "docs/code/nope.md", "code/CONVERT.md"] {
        assert!(project::resolve_doc(&docs, bad).is_err(), "{}", bad);
    }
}
