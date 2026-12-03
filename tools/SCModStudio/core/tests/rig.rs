//! The Rigs section's core: a rig folder opened and saved through the sidecar (never inside a game folder), and its
//! picture read by reference (the game's, or a file in the rig folder), nothing copied.
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::json;
use studio_core::profiles::{self, Profile};
use studio_core::rig;
use studio_core::sidecar::{Sidecar, SidecarCmd};

fn sidecar() -> Sidecar {
    let script = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("sidecar").join("scmk_sidecar.py");
    Sidecar::new(SidecarCmd::python(&script))
}

fn a_game(root: &Path) -> Profile {
    let g = root.join("Game");
    fs::create_dir_all(g.join("game").join("images").join("scenes")).unwrap();
    fs::create_dir_all(g.join("renpy")).unwrap();
    fs::write(g.join("Game.exe"), b"").unwrap();
    fs::write(g.join("game").join("images").join("scenes").join("body.png"), b"the game's body").unwrap();
    profiles::detect(&g).unwrap()
}

fn files(dir: &Path) -> Vec<(PathBuf, Vec<u8>, std::time::SystemTime)> {
    let mut out = Vec::new();
    for e in fs::read_dir(dir).unwrap() {
        let e = e.unwrap();
        let m = e.metadata().unwrap();
        if m.is_dir() {
            out.extend(files(&e.path()));
        } else {
            out.push((e.path(), fs::read(e.path()).unwrap(), m.modified().unwrap()));
        }
    }
    out.sort();
    out
}

fn bandit(root: &Path) -> Option<PathBuf> {
    let src = Path::new(r"C:\games\modding\mods\SCMotion\rigs\bandit");
    if !src.is_dir() {
        return None;
    }
    let dst = root.join("bandit");
    fs::create_dir_all(&dst).unwrap();
    for e in fs::read_dir(src).unwrap() {
        let e = e.unwrap();
        fs::copy(e.path(), dst.join(e.file_name())).unwrap();
    }
    Some(dst)
}

#[test]
fn a_rig_inside_a_game_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let mut s = sidecar();
    let inside = g.folder.join("mods").join("MyRig");
    let e = rig::new(&mut s, &ps, &inside, &json!({"game": "images/scenes/body.png"}), &json!([1920, 1080])).unwrap_err();
    assert!(e.message.contains("game folder"), "{}", e.message);
    assert!(!g.folder.join("mods").exists());
    // a rig made elsewhere, then saved as if it were in the game: refused, nothing written
    let out = dir.path().join("MyRig");
    let o = rig::new(&mut s, &ps, &out, &json!({"game": "images/scenes/body.png"}), &json!([1920, 1080])).unwrap();
    assert!(rig::save(&mut s, &ps, &inside, &o["model"], &json!(null)).is_err());
    assert!(!inside.exists());
}

#[test]
fn saving_writes_only_the_rig_files() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let Some(folder) = bandit(dir.path()) else { return };
    let game_before = files(&g.folder);
    let before = files(&folder);
    let mut s = sidecar();
    let mut o = rig::open(&mut s, &folder).unwrap();
    for b in o["model"]["bones"].as_array_mut().unwrap() {
        if b["name"] == "belly" {
            b["px"] = json!(b["px"].as_f64().unwrap() + 10.0);
        }
    }
    assert_eq!(rig::save(&mut s, &ps, &folder, &o["model"], &json!(null)).unwrap(), Vec::<String>::new());
    let after = files(&folder);
    let changed: Vec<String> = before
        .iter()
        .zip(after.iter())
        .filter(|(a, b)| a.1 != b.1)
        .map(|(a, _)| a.0.file_name().unwrap().to_string_lossy().to_string())
        .collect();
    assert_eq!(before.len(), after.len());
    assert_eq!(changed, ["skeleton.json"]);
    rig::picture(Some(&g), &folder, &json!({"game": "images/scenes/body.png"})).unwrap();
    assert_eq!(files(&g.folder), game_before);
}

#[test]
fn the_picture_is_read_not_copied() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let folder = dir.path().join("MyRig");
    fs::create_dir_all(folder.join("pics")).unwrap();
    fs::write(folder.join("pics").join("mine.png"), b"mine").unwrap();
    fs::write(dir.path().join("secret.png"), b"not the rig's").unwrap();
    let before = files(dir.path());
    assert_eq!(rig::picture(Some(&g), &folder, &json!({"game": "images/scenes/body.png"})).unwrap(), b"the game's body");
    assert_eq!(rig::picture(None, &folder, &json!({"file": "pics/mine.png"})).unwrap(), b"mine");
    for bad in [json!({"file": "../secret.png"}), json!({"game": "../../secret.png"}), json!({"url": "x"}), json!(null)] {
        assert!(rig::picture(Some(&g), &folder, &bad).is_err(), "{}", bad);
    }
    let e = rig::picture(None, &folder, &json!({"game": "images/scenes/body.png"})).unwrap_err();
    assert!(e.message.contains("choose the game"), "{}", e.message);
    assert_eq!(files(dir.path()), before);
}

#[test]
fn preview_writes_nothing() {
    // 0.9.11: what the kit would play after a save (the unsaved model's files, the kit's shader), written nowhere
    let dir = tempfile::tempdir().unwrap();
    let folder = dir.path().join("MyRig");
    let mut s = sidecar();
    let o = rig::new(&mut s, &[], &folder, &json!({"game": "images/scenes/body.png"}), &json!([800, 600])).unwrap();
    let before = files(dir.path());
    let mut model = o["model"].clone();
    model["bones"].as_array_mut().unwrap().push(json!({"name": "hip", "parent": "root", "px": 500, "py": 350, "used": []}));
    let p = rig::preview(&mut s, &folder, &model).unwrap();
    assert_eq!(p["errors"], json!([]));
    assert_eq!(p["skeleton"]["bones"][1]["name"], "hip");
    assert_eq!(p["anim"], "still");
    assert!(p["shaders"]["1"]["code"].as_str().unwrap().contains("u_c0"));
    assert_eq!(files(dir.path()), before);
}

#[test]
fn saving_motion_writes_the_rig_and_motion_json_only() {
    // 0.9.12: a generator given to a new rig's bone: skeleton.json gets its keys, motion.json its recipe, nothing else
    let dir = tempfile::tempdir().unwrap();
    let folder = dir.path().join("MyRig");
    let mut s = sidecar();
    let o = rig::new(&mut s, &[], &folder, &json!({"game": "images/scenes/body.png"}), &json!([800, 600])).unwrap();
    let before = files(dir.path());
    let mut model = o["model"].clone();
    let still = &mut model["motion"]["animations"][0];
    still["made"] = json!("generators");
    still["length"] = json!(0.8);
    still["per_stroke"] = json!(16);
    still["generators"] = json!({"root": {"x": [{"kind": "push", "amount": 25, "lag": 0}]}});
    assert_eq!(rig::save(&mut s, &[], &folder, &model, &json!(null)).unwrap(), Vec::<String>::new());
    let after = files(dir.path());
    let changed: Vec<String> = after
        .iter()
        .filter(|a| !before.iter().any(|b| b.0 == a.0 && b.1 == a.1))
        .map(|a| a.0.file_name().unwrap().to_string_lossy().to_string())
        .collect();
    assert_eq!(changed, ["motion.json", "skeleton.json"]);
    let recipe: serde_json::Value = serde_json::from_slice(&fs::read(folder.join("motion.json")).unwrap()).unwrap();
    assert_eq!(recipe["animations"]["still"]["bones"]["root"]["x"][0]["amount"], 25);
}

#[test]
fn import_and_export_inside_a_game_are_refused() {
    // 0.9.13: a rig imported into a game folder, out of one, or exported into one: refused, nothing written
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let mut s = sidecar();
    let mine = dir.path().join("Mine");
    rig::new(&mut s, &ps, &mine, &json!({"game": "images/scenes/body.png"}), &json!([800, 600])).unwrap();
    let game_before = files(&g.folder);
    let inside = g.folder.join("mods").join("Rig");
    assert!(rig::import(&mut s, &ps, &mine, &inside, &json!(null), &json!(null)).is_err());
    assert!(rig::export(&mut s, &ps, &mine, &inside).is_err());
    let rig_in_game = g.folder.join("game").join("rig");
    fs::create_dir_all(&rig_in_game).unwrap();
    for n in ["skeleton.json", "skin.json"] {
        fs::copy(mine.join(n), rig_in_game.join(n)).unwrap();
    }
    let game_before2 = files(&g.folder);
    assert!(rig::import(&mut s, &ps, &rig_in_game, &dir.path().join("Out"), &json!(null), &json!(null)).is_err());
    assert!(!dir.path().join("Out").exists());
    assert_eq!(files(&g.folder), game_before2);
    assert!(game_before.len() < game_before2.len());
    let out = dir.path().join("Exported");
    assert_eq!(rig::export(&mut s, &ps, &mine, &out).unwrap(), vec!["skeleton.json", "skin.json"]);
}

#[test]
fn export_out_of_a_game_is_refused() {
    // a rig folder inside a game: exporting it would copy the game's files out
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let mut s = sidecar();
    let mine = dir.path().join("Mine");
    rig::new(&mut s, &ps, &mine, &json!({"game": "images/scenes/body.png"}), &json!([800, 600])).unwrap();
    let in_game = g.folder.join("game").join("rig");
    fs::create_dir_all(&in_game).unwrap();
    for n in ["skeleton.json", "skin.json"] {
        fs::copy(mine.join(n), in_game.join(n)).unwrap();
    }
    let out = dir.path().join("Out");
    let e = rig::export(&mut s, &ps, &in_game, &out).unwrap_err();
    assert!(e.message.contains("game"), "{}", e.message);
    assert!(!out.exists());
}
